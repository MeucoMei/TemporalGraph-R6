[CmdletBinding()]
param(
    [ValidateSet('wikipedia','reddit','GoogleLocal')]
    [string] $Dataset='wikipedia',
    [ValidateSet('0','1','2')]
    [int[]] $Seeds=@(0,1,2)
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
$env:PYTHONUTF8='1'
$env:PYTHONUNBUFFERED='1'
$env:TEMP=Join-Path $root 'environment\tmp'
$env:TMP=$env:TEMP
$torchPython=Join-Path $root 'envs\craft\Scripts\python.exe'
$dataDir=Join-Path $root 'data'
$repo=Join-Path $root 'official\CRAFT'
$config=@{
    wikipedia=@{neighbors=120; hidden='0.1'; attention='0.1'; embedding='0.2'; layers=1; dim=64; repeat=$true; collision=$true}
    reddit=@{neighbors=120; hidden='0.1'; attention='0.2'; embedding='0.1'; layers=1; dim=64; repeat=$true; collision=$true}
    GoogleLocal=@{neighbors=60; hidden='0.2'; attention='0.1'; embedding='0.2'; layers=2; dim=128; repeat=$false; collision=$false}
}[$Dataset]
$envRecord=Join-Path $root "environment\craft_runtime.json"
& $torchPython -u (Join-Path $root 'scripts\check_craft_cuda.py') $envRecord
if ($LASTEXITCODE -ne 0) {throw "CRAFT runtime failed its CUDA probe"}
$required=if ($Dataset -eq 'GoogleLocal') {@('GoogleLocal.csv','GoogleLocal_test_ns.npy')} else {@("ml_$Dataset.csv","ml_$Dataset.npy","ml_${Dataset}_node.npy")}
foreach ($fileName in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $dataDir "$Dataset\$fileName") -PathType Leaf)) {throw "Missing $fileName"}
}
Push-Location -LiteralPath $repo
try {
    foreach ($seed in $Seeds) {
        $arguments=@(
            'train_link_prediction.py', '--dataset_name', $Dataset,
            '--dataset_path', $dataDir, '--save_model_path', (Join-Path $root 'checkpoints\craft'),
            '--model_name', 'CRAFT', '--batch_size', '200', '--gpu', '0',
            '--num_neighbors', $config.neighbors, '--embedding_size', $config.dim,
            '--loss', 'BPR', '--hidden_dropout', $config.hidden,
            '--attn_dropout_prob', $config.attention, '--emb_dropout_prob', $config.embedding,
            '--shuffle', '--output_cat_time_intervals', '--num_output_layer', '2',
            '--num_layers', $config.layers, '--use_pos', '--use_mrr_val',
            '--learning_rate', '0.0001', '--num_epochs', '200', '--patience', '15',
            '--num_runs', '1', '--seed', $seed, '--version', 'r6'
        )
        if ($config.repeat) {$arguments+='--output_cat_repeat_times'}
        if ($config.collision) {$arguments+='--collision_check'}
        $signature="CRAFT_seed${seed}_batchsize200_num_neighbors$($config.neighbors)_dropout0.1_numlayers$($config.layers)_vr6"
        $resultPath=Join-Path $repo "saved_results\$Dataset\CRAFT\$signature.json"
        $seedCheckpoint=Join-Path $root "checkpoints\craft\$Dataset\CRAFT\$signature"
        $rankPath=Join-Path $seedCheckpoint 'test_ranks.npz'
        $markerPath=Join-Path $seedCheckpoint 'complete.json'
        $checkpointPath=Join-Path $seedCheckpoint "$signature.pkl"
        if ((Test-Path -LiteralPath $resultPath) -and (Test-Path -LiteralPath $rankPath) -and (Test-Path -LiteralPath $markerPath)) {
            $marker=Get-Content -LiteralPath $markerPath -Raw | ConvertFrom-Json
            if ($marker.exit_code -eq 0 -and $marker.ranks_sha256 -eq (Get-FileHash -Algorithm SHA256 -LiteralPath $rankPath).Hash -and
                $marker.model_sha256 -eq (Get-FileHash -Algorithm SHA256 -LiteralPath $checkpointPath).Hash -and
                $marker.result_sha256 -eq (Get-FileHash -Algorithm SHA256 -LiteralPath $resultPath).Hash) {
                Write-Output "Verified completed $Dataset seed $seed"
                continue
            }
            throw "A completed seed failed its integrity check: $Dataset seed $seed"
        }
        $attempt=Get-Date -Format 'yyyyMMdd_HHmmss_fff'
        $log=Join-Path $root "logs\craft_${Dataset}_seed${seed}_$attempt.log"
        $sourceHashes=[ordered]@{}
        foreach($sourceName in 'train_link_prediction.py','evaluate_models_utils.py','utils/DataLoader.py',
                'utils/EarlyStopping.py','craft_audit_runtime.py','craft_last_history.py'){
            $sourceHashes[$sourceName]=(Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $repo $sourceName)).Hash.ToLowerInvariant()
        }
        @{executable=$torchPython; cwd=$repo; argv=$arguments; started=(Get-Date -Format o);
          upstream_revision=(git rev-parse HEAD).Trim(); source_sha256=$sourceHashes} |
            ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 (Join-Path $root "logs\craft_${Dataset}_seed${seed}_$attempt.config.json")
        $PSNativeCommandUseErrorActionPreference=$false
        & $torchPython -u @arguments *> $log
        $exitCode=$LASTEXITCODE
        if ($exitCode -ne 0 -or -not (Test-Path -LiteralPath $resultPath) -or -not (Test-Path -LiteralPath $rankPath) -or -not (Test-Path -LiteralPath $checkpointPath)) {
            @{exit_code=$exitCode; status='FAIL'; log=$log} | ConvertTo-Json | Set-Content -Encoding utf8 "$log.exit.json"
            throw ("CRAFT exited with incomplete artifacts for $Dataset seed " + $seed + ". See " + $log)
        }
        @{exit_code=$exitCode; status='PASS'; log=$log; model_sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $checkpointPath).Hash;
          ranks_sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $rankPath).Hash; result_sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $resultPath).Hash} |
            ConvertTo-Json | Set-Content -Encoding utf8 $markerPath
        Write-Output "Completed $Dataset seed $seed"
    }
}
finally {Pop-Location}

