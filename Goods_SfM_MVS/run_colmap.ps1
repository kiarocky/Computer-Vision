param(
    [string]$ColmapExe = $env:COLMAP_EXE,
    [string]$OpenMvsBin = $env:OPENMVS_BIN,
    [string]$PythonExe = 'python',
    [int]$MaxResolution = 1280,
    [int]$ResolutionLevel = 1,
    [switch]$SkipDense
)
$ErrorActionPreference = 'Stop'
# Native stderr is not necessarily a failure; use exit codes below.

if (-not $ColmapExe) { $ColmapExe = 'colmap' }
if (-not (Test-Path $OpenMvsBin -PathType Container)) { throw "OpenMVS folder not found: $OpenMvsBin. Pass -OpenMvsBin." }
$OpenMvsBin = (Resolve-Path $OpenMvsBin).Path
$images = (Resolve-Path (Join-Path $PSScriptRoot 'images')).Path
$masks = (Resolve-Path (Join-Path $PSScriptRoot 'masks')).Path
$work = Join-Path $PSScriptRoot 'reconstruction'
$db = Join-Path $work 'database.db'
$sparse = Join-Path $work 'sparse'
$dense = Join-Path $work 'dense'
$mvs = Join-Path $work 'openmvs'
$results = Join-Path $PSScriptRoot 'results'
$logDir = Join-Path $work 'logs'
$imageFiles = @(Get-ChildItem $images -File -Filter '*.jpg' | Sort-Object Name)
if ($imageFiles.Count -lt 12) { throw "Expected at least 12 overlapping views; found $($imageFiles.Count)." }
foreach ($image in $imageFiles) {
    $mask = Join-Path $masks ($image.BaseName + '.png')
    if (-not (Test-Path $mask -PathType Leaf)) { throw "Missing foreground mask for $($image.Name): $mask" }
}
New-Item -ItemType Directory -Force $work,$sparse,$logDir,$results | Out-Null
if (Test-Path $db) { Remove-Item -LiteralPath $db -Force }
foreach ($path in @($sparse,$dense,$mvs)) { if (Test-Path $path) { Remove-Item -LiteralPath $path -Recurse -Force } }
New-Item -ItemType Directory -Force $sparse | Out-Null

Write-Host "Extracting SIFT features from $($imageFiles.Count) masked shoe views..."
& {
    $ErrorActionPreference = 'Continue'
    & $ColmapExe feature_extractor --database_path $db --image_path $images `
    --ImageReader.mask_path $masks --ImageReader.single_camera 1 --ImageReader.camera_model SIMPLE_RADIAL `
    --FeatureExtraction.use_gpu 0 --FeatureExtraction.num_threads 4 --SiftExtraction.max_num_features 16000 `
    2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $logDir 'feature_extractor.log')
}
if ($LASTEXITCODE -ne 0) { throw 'COLMAP feature extraction failed.' }

Write-Host 'Matching all view pairs...'
& {
    $ErrorActionPreference = 'Continue'
    & $ColmapExe exhaustive_matcher --database_path $db --FeatureMatching.use_gpu 0 --FeatureMatching.num_threads 4 `
    2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $logDir 'exhaustive_matcher.log')
}
if ($LASTEXITCODE -ne 0) { throw 'COLMAP exhaustive matching failed.' }

Write-Host 'Building sparse reconstruction...'
& {
    $ErrorActionPreference = 'Continue'
    & $ColmapExe mapper --database_path $db --image_path $images --output_path $sparse `
    --Mapper.init_min_num_inliers 40 --Mapper.init_min_tri_angle 0.1 --Mapper.min_num_matches 10 `
    --Mapper.abs_pose_min_num_inliers 10 --Mapper.abs_pose_min_inlier_ratio 0.05 `
    2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $logDir 'mapper.log')
}
if ($LASTEXITCODE -ne 0) { throw 'COLMAP mapper failed.' }

$best = $null; $bestRegistered = -1; $bestSummary = ''
foreach ($candidate in (Get-ChildItem $sparse -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'images.bin') })) {
    $summary = (& {
        $ErrorActionPreference = 'Continue'
        & $ColmapExe model_analyzer --path $candidate.FullName 2>&1 | ForEach-Object { $_.ToString() } | Out-String
    })
    if ($LASTEXITCODE -ne 0) { throw 'COLMAP model analyzer failed.' }
    if ($summary -match 'Registered images:\s*(\d+)') {
        $count = [int]$Matches[1]
        if ($count -gt $bestRegistered) { $best = $candidate; $bestRegistered = $count; $bestSummary = $summary }
    }
}
if (-not $best) { throw 'COLMAP did not produce a registered sparse model.' }
$bestSummary | Set-Content -Encoding utf8 (Join-Path $results 'sparse_summary.txt')
Write-Host "Best sparse model: $bestRegistered/$($imageFiles.Count) registered views"
if ($SkipDense) { Write-Host "Sparse model saved at $($best.FullName)"; exit 0 }
if ($bestRegistered -lt [Math]::Ceiling($imageFiles.Count * 0.65)) { throw "Only $bestRegistered/$($imageFiles.Count) views registered; refusing to publish a weak mesh." }

Write-Host 'Undistorting registered images for OpenMVS...'
& {
    $ErrorActionPreference = 'Continue'
    & $ColmapExe image_undistorter --image_path $images --input_path $best.FullName --output_path $dense `
    --output_type COLMAP --max_image_size $MaxResolution `
    2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $logDir 'image_undistorter.log')
}
if ($LASTEXITCODE -ne 0) { throw 'COLMAP image undistortion failed.' }

$interface = Join-Path $OpenMvsBin 'InterfaceCOLMAP.exe'
$densify = Join-Path $OpenMvsBin 'DensifyPointCloud.exe'
$mesh = Join-Path $OpenMvsBin 'ReconstructMesh.exe'
foreach ($tool in @($interface,$densify,$mesh)) { if (-not (Test-Path $tool -PathType Leaf)) { throw "Required OpenMVS tool missing: $tool" } }
New-Item -ItemType Directory -Force $mvs | Out-Null
& {
    $ErrorActionPreference = 'Continue'
    & $interface -i $dense -o (Join-Path $mvs 'scene.mvs') --image-folder (Join-Path $dense 'images') `
    2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $logDir 'openmvs_import.log')
}
if ($LASTEXITCODE -ne 0) { throw 'OpenMVS import failed.' }
Push-Location $mvs
try {
    & {
        $ErrorActionPreference = 'Continue'
        & $densify 'scene.mvs' --force-neighbors-from-images 1 --resolution-level $ResolutionLevel `
        --max-resolution $MaxResolution --min-resolution 640 --number-views 8 --max-threads 4 `
        2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $logDir 'densify.log')
    }
    if ($LASTEXITCODE -ne 0) { throw 'OpenMVS densification failed.' }
    & {
        $ErrorActionPreference = 'Continue'
        & $mesh 'scene_dense.mvs' -p 'scene_dense.ply' --free-space-support 1 --remove-spurious 4 `
        --remove-spikes 1 --close-holes 0 --smooth 0 `
        2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $logDir 'reconstruct_mesh.log')
    }
    if ($LASTEXITCODE -ne 0) { throw 'OpenMVS meshing failed.' }
} finally { Pop-Location }

$densePly = Join-Path $mvs 'scene_dense.ply'
$meshPly = Join-Path $mvs 'scene_dense_mesh.ply'
if (-not (Test-Path $densePly) -or -not (Test-Path $meshPly)) { throw 'OpenMVS did not create both expected PLY outputs.' }
$savedDense = Join-Path $results 'shoe_dense_points.ply'
$savedMesh = Join-Path $results 'shoe_mesh.ply'
Copy-Item $densePly $savedDense -Force
Copy-Item $meshPly $savedMesh -Force
$previewScript = Join-Path $PSScriptRoot 'tools\make_preview.py'
$viewerScript = Join-Path $PSScriptRoot 'tools\make_interactive_preview.py'
& $PythonExe $previewScript $savedMesh (Join-Path $results 'shoe_mesh_preview.png') `
    --title 'Adidas sports shoe — shaded SfM + MVS surface mesh'
if ($LASTEXITCODE -ne 0) { throw 'Could not render mesh preview.' }
& $PythonExe $viewerScript $savedMesh (Join-Path $results 'shoe_mesh_viewer.html') `
    --title 'Adidas sports shoe — COLMAP + OpenMVS reconstruction' `
    --description 'SfM/MVS reconstruction from 48 masked multi-view diffuse renders. The coordinate scale and orientation are arbitrary; compare to the attributed reference mesh for shape evaluation.'
if ($LASTEXITCODE -ne 0) { throw 'Could not generate the interactive mesh viewer.' }
& $PythonExe (Join-Path $PSScriptRoot 'tools\evaluate_mesh.py')
if ($LASTEXITCODE -ne 0) { throw 'Reference-mesh evaluation failed.' }
Write-Host "3D shoe mesh: $savedMesh"
Write-Host "Interactive viewer: $(Join-Path $results 'shoe_mesh_viewer.html')"
