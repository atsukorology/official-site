import unittest
from unittest.mock import patch, Mock
from pathlib import Path
from io import BytesIO

from pipeline import build_month, fetch_events, render, autofill, load_events


def event(start, end, **extra):
    return dict(id='test', start=start, end=end, location='土浦ピアタウン（茨城県土浦市）', **extra)


class CalendarRegressionTests(unittest.TestCase):
    def test_november_2026_uses_six_rows_and_sunday_start(self):
        model = build_month('2026-11', [event('2026-11-01T11:00:00+09:00', '2026-11-01T16:00:00+09:00')])
        self.assertEqual((model['offset'], model['day_count']), (6, 30))
        self.assertEqual(model['days'], {'2026-11-01': ['土浦']})

    def test_all_day_end_is_exclusive_across_month_boundary(self):
        model = build_month('2026-11', [event({'date': '2026-10-31'}, {'date': '2026-11-03'})])
        self.assertEqual(list(model['days']), ['2026-11-01', '2026-11-02'])

    def test_midnight_end_does_not_add_extra_day(self):
        model = build_month('2026-11', [event('2026-11-01T22:00:00+09:00', '2026-11-02T00:00:00+09:00')])
        self.assertEqual(list(model['days']), ['2026-11-01'])

    def test_utc_event_is_placed_in_japanese_date(self):
        model = build_month('2026-11', [event({'dateTime': '2026-10-31T17:00:00Z'}, {'dateTime': '2026-10-31T18:00:00Z'})])
        self.assertEqual(list(model['days']), ['2026-11-01'])

    def test_cancelled_and_duplicate_events_are_removed(self):
        confirmed = event('2026-11-02T11:00:00+09:00', '2026-11-02T16:00:00+09:00')
        cancelled = dict(confirmed, id='cancelled', status='cancelled')
        model = build_month('2026-11', [confirmed, confirmed, cancelled])
        self.assertEqual(model['days'], {'2026-11-02': ['土浦']})

    def test_explicit_label_beats_location_alias(self):
        model = build_month('2026-11', [event('2026-11-02', '2026-11-03', description='<p>CanvaLabel: ピア</p>')], {'土浦': '土浦'})
        self.assertEqual(model['days']['2026-11-02'], ['ピア'])

    def test_leap_year_and_empty_month(self):
        self.assertEqual(build_month('2028-02', [])['day_count'], 29)
        self.assertEqual(build_month('2026-02', [])['days'], {})

    def test_overflow_is_rejected_instead_of_silently_dropping_events(self):
        events = [dict(event('2026-11-02', '2026-11-03'), id=str(i), location=label) for i, label in enumerate(['土浦', '水戸', 'つくば'])]
        with self.assertRaisesRegex(ValueError, 'More than two'):
            build_month('2026-11', events)

    @patch('pipeline.request')
    @patch('oauth.access_token', return_value='test-token')
    def test_calendar_pagination_is_not_truncated(self, _, request):
        request.side_effect = [{'items': [{'id': 'a'}], 'nextPageToken': 'next'}, {'items': [{'id': 'b'}]}]
        self.assertEqual([x['id'] for x in fetch_events('2026-11')], ['a', 'b'])
        self.assertIn('pageToken=next', request.call_args_list[1].args[0])
        self.assertIn('singleEvents=true', request.call_args_list[0].args[0])

    @patch('pipeline.request', return_value={'dataset': {'MONTH': {'type': 'text'}}})
    def test_wrong_template_schema_stops_before_upload(self, request):
        with self.assertRaisesRegex(ValueError, 'Template schema'):
            autofill(build_month('2026-11', []), Path('unused.png'), 'design', 'token')
        self.assertEqual(request.call_count, 1)

    def test_render_is_transparent_and_two_labels_fit(self):
        from PIL import Image
        events = [dict(event('2026-11-30', '2026-12-01'), id=str(i), location=label) for i, label in enumerate(['土浦', '水戸'])]
        target = BytesIO()
        render(build_month('2026-11', events), target)
        target.seek(0)
        with Image.open(target) as image:
            self.assertEqual(image.size, (1508, 1824))
            self.assertEqual(image.getpixel((0, 0))[3], 0)

    def test_invalid_input_cannot_silently_generate_empty_calendar(self):
        for source in [{}, {'events': None}, {'items': ['not an event']}]:
            with self.assertRaises(ValueError):
                load_events(source)

    def test_unrelated_month_event_does_not_fail_short_label_validation(self):
        model = build_month('2026-11', [event('2026-10-01', '2026-10-02', summary='not shown')])
        self.assertEqual(model['days'], {})

    @patch('pipeline.request')
    @patch('pipeline.poll')
    def test_resume_acknowledged_autofill_never_creates_another_design(self, poll, request):
        completed = {'id': 'fill-job', 'status': 'success', 'result': {'design': {'id': 'new-design'}}}
        poll.return_value = completed
        state = {'stage': 'autofill_submitted', 'autofill_job_id': 'fill-job'}
        checkpoint = Mock()
        self.assertEqual(autofill({}, Path('unused.png'), 'template', 'token', state, checkpoint), completed)
        request.assert_not_called()
        poll.assert_called_once_with('/autofills/fill-job', 'token')
        self.assertEqual(state['stage'], 'complete')
        # A later repeat returns the same saved result without network access.
        poll.reset_mock()
        autofill({}, Path('unused.png'), 'template', 'token', state, checkpoint)
        poll.assert_not_called()

    @patch('pipeline.request')
    def test_ambiguous_post_is_never_resubmitted(self, request):
        for phase in ['upload_submitting', 'autofill_submitting']:
            with self.assertRaisesRegex(RuntimeError, 'outcome is unknown'):
                autofill({}, Path('unused.png'), 'template', 'token', {'stage': phase})
        request.assert_not_called()

    @patch('pipeline.request')
    @patch('pipeline.poll')
    def test_upload_timeout_keeps_job_id_then_resumes_without_reupload(self, poll, request):
        dataset = {'MONTH': {'type': 'text'}, 'YEAR': {'type': 'text'}, 'CALENDAR_GRID': {'type': 'image'}}
        request.side_effect = [{'dataset': dataset}, {'job': {'id': 'upload-job'}}]
        poll.side_effect = TimeoutError('still running')
        image = Mock(name='image')
        image.name = 'calendar.png'
        image.read_bytes.return_value = b'png'
        state = {}
        with self.assertRaises(TimeoutError):
            autofill(build_month('2026-11', []), image, 'template', 'token', state)
        self.assertEqual(state['upload_job_id'], 'upload-job')
        self.assertEqual(state['stage'], 'upload_submitted')
        request.reset_mock()
        request.side_effect = [{'dataset': dataset}, {'job': {'id': 'fill-job'}}]
        poll.side_effect = [{'asset': {'id': 'asset'}}, {'status': 'success'}]
        autofill(build_month('2026-11', []), image, 'template', 'token', state)
        self.assertEqual([call.args[0] for call in request.call_args_list],
                         ['https://api.canva.com/rest/v1/designs/template/dataset', 'https://api.canva.com/rest/v1/autofills'])
        self.assertEqual(state['stage'], 'complete')


if __name__ == '__main__':
    unittest.main()
