# Uses a dedicated named volume and loopback ports. Run from Assignment2.
$ErrorActionPreference = 'Stop'
$docker = (Get-Command docker -ErrorAction Stop).Source
$image = 'tugraph/tugraph-runtime-centos7:4.5.2'
$name = 'tugraph-assignment2'
$volume = 'tugraph-assignment2-data'
$mount = "type=bind,source=$PSScriptRoot,target=/workspace,readonly"
$database = "type=volume,source=$volume,target=/var/lib/lgraph/data"
$existing = & $docker ps -a --filter "name=^/${name}$" --format '{{.Names}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker engine is unavailable' }
if ($existing) {
    & $docker start $name
    if ($LASTEXITCODE -ne 0) { throw 'Existing assignment container did not start' }
    return
}
$existingVolume = & $docker volume ls --filter "name=^$volume$" --format '{{.Name}}'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect Docker volumes' }
if ($existingVolume) { throw 'An Assignment2 volume already exists without a container. Inspect it before importing.' }
if (-not (Test-Path (Join-Path $PSScriptRoot 'data\messages.csv'))) { throw 'Run prepare.py first' }
& $docker image inspect $image *> $null
if ($LASTEXITCODE -ne 0) {
    & $docker pull $image
    if ($LASTEXITCODE -ne 0) { throw 'Image unavailable' }
}
& $docker run --rm --mount $database --mount $mount $image lgraph_import -c /workspace/data/import.json -d /var/lib/lgraph/data -g college_msg --overwrite false --continue_on_error false
if ($LASTEXITCODE -ne 0) { throw 'Data import failed' }
& $docker run -d --name $name -p 127.0.0.1:7072:7070 -p 127.0.0.1:7689:7687 --mount $database $image
if ($LASTEXITCODE -ne 0) { throw 'Container startup failed' }
