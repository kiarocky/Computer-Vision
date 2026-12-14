param(
    [string]$ColmapExe = $env:COLMAP_EXE,
    [string]$OpenMvsBin = (Join-Path $PSScriptRoot '..\tools\openmvs\vc17\x64\Release'),
    [string]$PythonExe = 'python',
    [string]$InitialImage1 = '',
    [string]$InitialImage2 = '',
    [string]$MaskPath = '',
    [int]$DenseResolutionLevel = 0,
    [int]$DenseMaxResolution = 960,
    [switch]$SkipDense
)
$ErrorActionPreference = 'Stop'
if (-not $ColmapExe) { $ColmapExe = 'colmap' }
if (Test-Path $OpenMvsBin) { $OpenMvsBin = (Resolve-Path $OpenMvsBin).Path }
$images = Join-Path $PSScriptRoot 'images'
$work = Join-Path $PSScriptRoot 'reconstruction'
$images = (Resolve-Path $images).Path
$work = [System.IO.Path]::GetFullPath($work)
$database = Join-Path $work 'database.db'
$sparse = Join-Path $work 'sparse'
$dense = Join-Path $work 'dense'
$mvs = Join-Path $work 'openmvs'
$results = Join-Path $PSScriptRoot 'results'
if (-not (Test-Path $images)) { throw "Images directory not found: $images. Run make_views.py first." }
if ($MaskPath) {
    if (-not (Test-Path $MaskPath -PathType Container)) { throw "Mask directory not found: $MaskPath" }
    $MaskPath = (Resolve-Path $MaskPath).Path
}
if ($InitialImage1 -or $InitialImage2) {
    if (-not ($InitialImage1 -and $InitialImage2)) { throw 'Set both InitialImage1 and InitialImage2, or leave both empty for automatic seed selection.' }
    if (-not (Test-Path (Join-Path $images $InitialImage1) -PathType Leaf)) { throw "Initial image not found: $InitialImage1" }
    if (-not (Test-Path (Join-Path $images $InitialImage2) -PathType Leaf)) { throw "Initial image not found: $InitialImage2" }
}
New-Item -ItemType Directory -Force -Path $work | Out-Null
if (Test-Path $database) { Remove-Item -LiteralPath $database -Force }
foreach ($path in @($sparse, $dense, $mvs)) {
    if (Test-Path $path) { Remove-Item -LiteralPath $path -Recurse -Force }
}
New-Item -ItemType Directory -Force -Path $sparse | Out-Null
$featureArgs = @('feature_extractor', '--database_path', $database, '--image_path', $images,
    '--ImageReader.single_camera', '1', '--ImageReader.camera_model', 'PINHOLE',
    '--ImageReader.camera_params', '480,480,479.5,479.5', '--FeatureExtraction.use_gpu', '0', '--FeatureExtraction.num_threads', '4')
if ($MaskPath) { $featureArgs += @('--ImageReader.mask_path', $MaskPath) }
& $ColmapExe @featureArgs
if ($LASTEXITCODE -ne 0) { throw 'COLMAP feature extraction failed.' }
& $ColmapExe exhaustive_matcher --database_path $database --FeatureMatching.use_gpu 0 --FeatureMatching.num_threads 4
if ($LASTEXITCODE -ne 0) { throw 'COLMAP feature matching failed.' }
$mapperArgs = @('--database_path', $database, '--image_path', $images, '--output_path', $sparse,
    '--Mapper.init_min_num_inliers', '100', '--Mapper.init_min_tri_angle', '0.1',
    '--Mapper.init_max_forward_motion', '0.999', '--Mapper.init_max_error', '8',
    '--Mapper.min_num_matches', '10', '--Mapper.abs_pose_min_num_inliers', '10',
    '--Mapper.abs_pose_min_inlier_ratio', '0.05')
if ($InitialImage1 -or $InitialImage2) {
    $id1 = & $PythonExe (Join-Path $PSScriptRoot 'get_colmap_image_id.py') $database $InitialImage1
    if ($LASTEXITCODE -ne 0) { throw "Could not find COLMAP image ID for $InitialImage1" }
    $id2 = & $PythonExe (Join-Path $PSScriptRoot 'get_colmap_image_id.py') $database $InitialImage2
    if ($LASTEXITCODE -ne 0) { throw "Could not find COLMAP image ID for $InitialImage2" }
    $mapperArgs += @('--Mapper.init_image_id1', [string]$id1, '--Mapper.init_image_id2', [string]$id2)
}
& $ColmapExe mapper @mapperArgs
if ($LASTEXITCODE -ne 0) { throw 'COLMAP sparse mapping failed.' }
$model = $null
$bestRegisteredImages = -1
foreach ($candidate in (Get-ChildItem $sparse -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'images.bin') })) {
    $summary = & $ColmapExe model_analyzer --path $candidate.FullName 2>&1
    $registeredLine = $summary | Select-String -Pattern 'Registered images:\s*(\d+)'
    if ($registeredLine -and [int]$registeredLine.Matches[0].Groups[1].Value -gt $bestRegisteredImages) {
        $bestRegisteredImages = [int]$registeredLine.Matches[0].Groups[1].Value
        $model = $candidate
    }
}
if (-not $model) { throw "No sparse model was registered. Check image overlap and feature matches." }
$modelSummary = @(& $ColmapExe model_analyzer --path $model.FullName 2>&1)
if ($LASTEXITCODE -ne 0) { throw 'COLMAP model analysis failed.' }
New-Item -ItemType Directory -Force -Path $results | Out-Null
$summaryPath = Join-Path $results 'sparse_summary.txt'
@(
    'COLMAP sparse reconstruction summary'
    "Selected model: sparse/$($model.Name)"
    "Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss K')"
    "Registered image coverage: $bestRegisteredImages / $((Get-ChildItem $images -File | Where-Object { $_.Extension -match '^\.(jpg|jpeg|png|tif|tiff)$' }).Count)"
    ''
    $modelSummary
) | Set-Content -LiteralPath $summaryPath -Encoding utf8
$modelSummary
if ($SkipDense) { Write-Host "Sparse SfM complete: $($model.FullName)"; exit 0 }
& $ColmapExe image_undistorter --image_path $images --input_path $model.FullName --output_path $dense --output_type COLMAP --max_image_size 1200
if ($LASTEXITCODE -ne 0) { throw 'COLMAP image undistortion failed.' }
foreach ($tool in @('InterfaceCOLMAP.exe','DensifyPointCloud.exe','ReconstructMesh.exe')) {
    if (-not (Test-Path (Join-Path $OpenMvsBin $tool))) { throw "OpenMVS tool missing: $(Join-Path $OpenMvsBin $tool). Install OpenMVS 2.4.0 or pass -OpenMvsBin." }
}
New-Item -ItemType Directory -Force -Path $mvs | Out-Null
$interface = Join-Path $OpenMvsBin 'InterfaceCOLMAP.exe'
$dense = (Resolve-Path $dense).Path
$mvs = (Resolve-Path $mvs).Path
& $interface -i $dense -o (Join-Path $mvs 'scene.mvs') --image-folder (Join-Path $dense 'images')
if ($LASTEXITCODE -ne 0) { throw 'OpenMVS COLMAP import failed.' }
Push-Location $mvs
try {
    & (Join-Path $OpenMvsBin 'DensifyPointCloud.exe') 'scene.mvs' --force-neighbors-from-images 1 --resolution-level $DenseResolutionLevel --max-resolution $DenseMaxResolution --min-resolution 640 --number-views 8 --max-threads 4
    if ($LASTEXITCODE -ne 0) { throw 'OpenMVS dense reconstruction failed.' }
    # Avoid sealing large unseen cavities: OpenMVS's default hole closing can
    # span gaps between sparse industrial structures and create a solid blob.
    & (Join-Path $OpenMvsBin 'ReconstructMesh.exe') 'scene_dense.mvs' -p 'scene_dense.ply' --free-space-support 1 --remove-spurious 4 --remove-spikes 1 --close-holes 0 --smooth 0
    if ($LASTEXITCODE -ne 0) { throw 'OpenMVS mesh reconstruction failed.' }
} finally { Pop-Location }
Write-Host "SfM sparse model: $($model.FullName)"
Write-Host "MVS dense point cloud: $(Join-Path $mvs 'scene_dense.ply')"
Write-Host "MVS mesh: $(Join-Path $mvs 'scene_dense_mesh.ply')"
$denseResult = Join-Path $mvs 'scene_dense.ply'
$meshResult = Join-Path $mvs 'scene_dense_mesh.ply'
if (-not (Test-Path $denseResult)) { throw "OpenMVS dense point cloud was not created: $denseResult" }
if (-not (Test-Path $meshResult)) { throw "OpenMVS surface mesh was not created: $meshResult" }
New-Item -ItemType Directory -Force -Path $results | Out-Null
$savedDense = Join-Path $results 'refinery_dense_points.ply'
$savedMesh = Join-Path $results 'refinery_mesh.ply'
$savedPng = Join-Path $results 'refinery_mesh_preview.png'
$savedViewer = Join-Path $results 'refinery_mesh_viewer.html'
Copy-Item -LiteralPath $denseResult -Destination $savedDense -Force
Copy-Item -LiteralPath $meshResult -Destination $savedMesh -Force
& $PythonExe (Join-Path $PSScriptRoot 'make_preview.py') $savedMesh $savedPng
if ($LASTEXITCODE -ne 0) { throw 'Shaded mesh preview generation failed.' }
& $PythonExe (Join-Path $PSScriptRoot 'make_interactive_preview.py') $savedMesh $savedViewer
if ($LASTEXITCODE -ne 0) { throw 'Interactive mesh viewer generation failed.' }
& $PythonExe (Join-Path $PSScriptRoot 'mesh_quality.py') $savedMesh (Join-Path $results 'mesh_quality.json')
if ($LASTEXITCODE -ne 0) { throw 'Mesh quality diagnostics failed.' }
Write-Host "Saved 3D results and previews under: $results"
