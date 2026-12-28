# Publish committed, reviewed source only. Invoked explicitly at the end of a repair.
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string[]]$Tags, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$expected = 'https://github.com/sus505092-netizen/yingyan-jp.git'
function Read-GitOutput {
    $result = & git @args
    if ($LASTEXITCODE -ne 0) { throw "Git failed ($LASTEXITCODE)" }
    return $result
}
if ((Read-GitOutput branch --show-current) -ne 'main') {throw 'Use the main checkout'}
if (Read-GitOutput status --porcelain) {throw 'Review and commit changes first'}
$targets = @(Read-GitOutput remote get-url --push --all origin)
if ($targets.Count -ne 1 -or $targets[0] -cne $expected) {throw 'Unexpected destination'}
$refs = @('refs/heads/main')
foreach ($tag in $Tags) {
    if ($tag -notmatch '^(baseline-[0-9.]+|fix/[a-zA-Z0-9._-]+|v[0-9]+\.[0-9]+\.[0-9]+)$') {throw "Invalid tag $tag"}
    $ref = 'refs/tags/' + $tag
    if ((Read-GitOutput cat-file -t $ref) -ne 'tag') {throw "Annotated tag required for $tag"}
    Read-GitOutput merge-base --is-ancestor "$ref^{}" main
    $refs += $ref
}
if ((Read-GitOutput rev-parse "$($refs[-1])^{}") -ne (Read-GitOutput rev-parse HEAD)) {
    throw 'The last tag must point to the release commit'
}
# Inspect every reachable version. Do not send deleted secrets via earlier commits.
$runtime = Join-Path $env:LOCALAPPDATA 'Programs\YingyanJP3\resources\app\runtime\python.exe'
if (!(Test-Path -LiteralPath $runtime)) { $runtime = 'python' }
& $runtime -B -X utf8 tools/public_check.py
if ($LASTEXITCODE -ne 0) {throw 'Public source review failed'}
$transport = @()
$uri = [uri]$expected
$system = [System.Net.WebRequest]::GetSystemWebProxy()
if (!$system.IsBypassed($uri)) {
    $route = $system.GetProxy($uri)
    if ($route.IsLoopback -and !$route.UserInfo) {
        $transport = @('-c', "http.https://github.com/.proxy=$($route.AbsoluteUri)")
    }
}
if ($CheckOnly) {
    Read-GitOutput @transport push --dry-run --atomic origin @refs
    return
}
Read-GitOutput @transport push --atomic --set-upstream origin @refs
$published = @(Read-GitOutput @transport ls-remote --refs origin @refs)
foreach ($ref in $refs) {
    $sha = Read-GitOutput rev-parse $ref
    if ($published -cnotcontains "$sha$([char]9)$ref") {throw "Not confirmed on GitHub $ref"}
    Write-Output "Verified $ref $sha"
}
