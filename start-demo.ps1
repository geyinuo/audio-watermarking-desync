param(
    [int]$Port = 8765,
    [string]$Frontend = "",
    [string]$Python = ""
)
$ErrorActionPreference = 'Stop'
$previous = $env:PYTHONPATH
$cache = $env:NUMBA_CACHE_DIR
Push-Location -LiteralPath $PSScriptRoot
try {
    $dist = Join-Path $PSScriptRoot 'site'
    if (-not $Frontend -and -not (Test-Path -LiteralPath (Join-Path $dist 'methods/qim_desync.json'))) {
        $candidates = @(
            (Join-Path $PSScriptRoot '../algorithm_research_frontend'),
            (Join-Path $PSScriptRoot '../../algorithm_reasearch/algorithm_research_frontend')
        )
        $Frontend = $candidates | Where-Object {
            Test-Path -LiteralPath (Join-Path $_ 'dist/methods/qim_desync.json')
        } | Select-Object -First 1
        if (-not $Frontend) {
            throw 'Frontend build not found. Pass -Frontend with the frontend repository path.'
        }
    }
    if (-not $Python) {
        $venvPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
        $Python = if (Test-Path -LiteralPath $venvPython) { $venvPython } else { 'python' }
    }
    $deps = Join-Path $PSScriptRoot '../../.local-deps'
    if (Test-Path -LiteralPath $deps) {
        $env:PYTHONPATH = (Resolve-Path -LiteralPath $deps).Path + ';' + $previous
        $env:NUMBA_CACHE_DIR = Join-Path $PSScriptRoot '../../.numba-cache'
    }
    if ($Frontend) { $dist = Join-Path $Frontend 'dist' }
    if (-not (Test-Path -LiteralPath (Join-Path $dist 'methods/qim_desync.json'))) {
        throw 'Build the course frontend first (npm install, npm run build).'
    }
    & $Python -m webapp --frontend $dist --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'Server startup failed. Check the port and Python environment.' }
} finally {
    Pop-Location
    $env:PYTHONPATH = $previous
    $env:NUMBA_CACHE_DIR = $cache
}
