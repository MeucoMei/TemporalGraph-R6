$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
$existing=Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
    $_.CommandLine -like '*train_link_prediction.py*' -and $_.CommandLine -like "*$root*"
}
if($existing){
    Write-Output 'CRAFT already has an active training process. Existing runs have been preserved.'
    exit 0
}
foreach($data in 'wikipedia','reddit','GoogleLocal'){
    & (Join-Path $PSScriptRoot 'start_craft_stage.ps1') -Dataset $data
}

