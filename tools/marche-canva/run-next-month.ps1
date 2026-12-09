param(
    [string]$Python = 'python',
    [switch]$Generate
)
$ErrorActionPreference = 'Stop'
$jst = [TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTimeOffset]::UtcNow, 'Tokyo Standard Time')
$month = $jst.AddMonths(1).ToString('yyyy-MM')
$pipeline = Join-Path $PSScriptRoot 'pipeline.py'
$arguments = @($pipeline, '--month', $month)
if ($Generate) { $arguments += '--generate' }
& $Python @arguments
if ($LASTEXITCODE -ne 0) { throw "Calendar generation failed (exit $LASTEXITCODE)." }
