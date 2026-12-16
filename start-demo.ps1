param(
    [int]$Port = 8765,
    [string]$Frontend = (Join-Path $PSScriptRoot "../../algorithm_reasearch/algorithm_research_frontend")
)
$ErrorActionPreference = 'Stop'
$previous = $env:PYTHONPATH
$cache = $env:NUMBA_CACHE_DIR
Push-Location -LiteralPath $PSScriptRoot
try {
    $deps = Join-Path $PSScriptRoot '../../.local-deps'
    if (Test-Path -LiteralPath $deps) {
        $env:PYTHONPATH = (Resolve-Path -LiteralPath $deps).Path + ';' + $previous
        $env:NUMBA_CACHE_DIR = Join-Path $PSScriptRoot '../../.numba-cache'
    }
    $dist = Join-Path $Frontend 'dist'
    if (-not (Test-Path -LiteralPath (Join-Path $dist 'methods/qim_desync.json'))) {
        throw 'Build the course frontend first (npm install, npm run build).'
    }
    python -m webapp --frontend $dist --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'Server startup failed. Check the port and Python environment.' }
} finally {
    Pop-Location
    $env:PYTHONPATH = $previous
    $env:NUMBA_CACHE_DIR = $cache
}
