import { getMapLocation } from './mapLocation';

const map = 'https://www.google.com/maps/search/?api=1&query=%E6%B0%B4%E6%88%B8';

test('shows only the venue and uses the supplied map link', () => {
    expect(getMapLocation(`水戸市民会館　${map}`)).toEqual({ label: '水戸市民会館', href: map });
});

test('preserves an address and generates a map search if no URL was supplied', () => {
    const venue = '芝山仁王尊（千葉県山武郡芝山町芝山298）';
    expect(getMapLocation(venue)).toEqual({
        label: venue,
        href: `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(venue)}`,
    });
});

test('labels a standalone short Maps URL without showing it', () => {
    const href = 'https://maps.app.goo.gl/abc123';
    expect(getMapLocation(href)).toEqual({ label: '地図を開く', href });
});

test('does not navigate to a URL pretending to be Google Maps', () => {
    expect(getMapLocation('https://www.google.com.example.com/maps/')).toBeNull();
    expect(getMapLocation('会場 https://www.google.com.example.com/maps/')).toEqual({
        label: '会場',
        href: 'https://www.google.com/maps/search/?api=1&query=%E4%BC%9A%E5%A0%B4',
    });
});
