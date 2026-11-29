# Native аргументы R2/R3

Пути ниже обозначают роли сохранённых входов и выходов опыта. Для повтора заменяйте их согласованно, сохраняя научные параметры; каждый OUT должен быть новым. Версии, лимиты и права запуска — в README.md, фактические результаты и receipts — в каноническом отчёте GOAL.
## Filter 3-4
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 3 --minNumOfConsistentCamsWithLowSimilarity 4 --output /root/photo-cad/quality/depth-filter/3-4 --rangeStart 0 --rangeSize 24
```
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 3 --minNumOfConsistentCamsWithLowSimilarity 4 --output /root/photo-cad/quality/depth-filter/3-4 --rangeStart 24 --rangeSize 24
```
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 3 --minNumOfConsistentCamsWithLowSimilarity 4 --output /root/photo-cad/quality/depth-filter/3-4 --rangeStart 48 --rangeSize 24
```
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 3 --minNumOfConsistentCamsWithLowSimilarity 4 --output /root/photo-cad/quality/depth-filter/3-4 --rangeStart 72 --rangeSize 24
```
## Fusion 3-4
```bash
aliceVision_meshing --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/quality/depth-filter/3-4 --estimateSpaceFromSfM True --estimateSpaceMinObservations 3 --estimateSpaceMinObservationAngle 10.0 --maxInputPoints 50000000 --maxPoints 5000000 --maxPointsPerVoxel 1000000 --minStep 2 --partitioning singleBlock --repartition multiResolution --angleFactor 15.0 --simFactor 15.0 --minVis 2 --pixSizeMarginInitCoef 2.0 --pixSizeMarginFinalCoef 4.0 --voteMarginFactor 4.0 --contributeMarginFactor 2.0 --simGaussianSizeInit 10.0 --simGaussianSize 10.0 --minAngleThreshold 1.0 --refineFuse True --helperPointsGridSize 10 --nPixelSizeBehind 4.0 --fullWeight 1.0 --voteFilteringForWeaklySupportedSurfaces True --addLandmarksToTheDensePointCloud False --invertTetrahedronBasedOnNeighborsNbIterations 10 --minSolidAngleRatio 0.2 --nbSolidAngleFilteringIterations 2 --colorizeOutput False --maxNbConnectedHelperPoints 50 --saveRawDensePointCloud True --exportDebugTetrahedralization False --seed 42 --verboseLevel info --outputMesh /root/photo-cad/quality/fusion/3-4/mesh.obj --output /root/photo-cad/quality/fusion/3-4/densePointCloud.usda --maxCoresAvailable 8
```
## Filter 2-3
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 2 --minNumOfConsistentCamsWithLowSimilarity 3 --output /root/photo-cad/quality/depth-filter/2-3 --rangeStart 0 --rangeSize 24
```
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 2 --minNumOfConsistentCamsWithLowSimilarity 3 --output /root/photo-cad/quality/depth-filter/2-3 --rangeStart 24 --rangeSize 24
```
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 2 --minNumOfConsistentCamsWithLowSimilarity 3 --output /root/photo-cad/quality/depth-filter/2-3 --rangeStart 48 --rangeSize 24
```
```bash
aliceVision_depthMapFiltering --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/work/runs/depth-origin/replay/DepthMap --minViewAngle 2 --maxViewAngle 70 --nNearestCams 10 --pixToleranceFactor 2 --pixSizeBall 0 --pixSizeBallWithLowSimilarity 0 --computeNormalMaps False --verboseLevel info --maxCoresAvailable 8 --minNumOfConsistentCams 2 --minNumOfConsistentCamsWithLowSimilarity 3 --output /root/photo-cad/quality/depth-filter/2-3 --rangeStart 72 --rangeSize 24
```
## Fusion 2-3
```bash
aliceVision_meshing --input /root/photo-cad/work/runs/standard/cache/IntrinsicsTransforming/0fc023b916f517a7c5cc59f7100ff125d45e2d7e/sfmData.usda --depthMapsFolder /root/photo-cad/quality/depth-filter/2-3 --estimateSpaceFromSfM True --estimateSpaceMinObservations 3 --estimateSpaceMinObservationAngle 10.0 --maxInputPoints 50000000 --maxPoints 5000000 --maxPointsPerVoxel 1000000 --minStep 2 --partitioning singleBlock --repartition multiResolution --angleFactor 15.0 --simFactor 15.0 --minVis 2 --pixSizeMarginInitCoef 2.0 --pixSizeMarginFinalCoef 4.0 --voteMarginFactor 4.0 --contributeMarginFactor 2.0 --simGaussianSizeInit 10.0 --simGaussianSize 10.0 --minAngleThreshold 1.0 --refineFuse True --helperPointsGridSize 10 --nPixelSizeBehind 4.0 --fullWeight 1.0 --voteFilteringForWeaklySupportedSurfaces True --addLandmarksToTheDensePointCloud False --invertTetrahedronBasedOnNeighborsNbIterations 10 --minSolidAngleRatio 0.2 --nbSolidAngleFilteringIterations 2 --colorizeOutput False --maxNbConnectedHelperPoints 50 --saveRawDensePointCloud True --exportDebugTetrahedralization False --seed 42 --verboseLevel info --outputMesh /root/photo-cad/quality/fusion/2-3/mesh.obj --output /root/photo-cad/quality/fusion/2-3/densePointCloud.usda --maxCoresAvailable 8
```
## Raw and final native PLY conversion
For each ARM directory, after successful native meshing:
```bash
aliceVision_convertSfMFormat --input "$ARM/densePointCloud_raw.abc" --output "$ARM/raw-fused-native.ply" --describerTypes unknown --views false --intrinsics false --extrinsics false --structure true --observations false --surveys false --maxCoresAvailable 8
aliceVision_convertSfMFormat --input "$ARM/densePointCloud.usda" --output "$ARM/final-native.ply" --describerTypes unknown --views false --intrinsics false --extrinsics false --structure true --observations false --surveys false --maxCoresAvailable 8
```

## Native AV final route (selected profile)

Historical absolute compute paths below identify file roles; substitute only paths consistently for another run. Check all private input SHAs and use fresh output directories. No execution is implied by a command in this file.

MeshFiltering: CPU 8, native memory hint 2147483648 bytes; native TTL 300 s / outer 360 s. Texturing: CPU 8, same native hint, AS 32 GiB, native TTL 2100 s / outer 2160 s. Existing runtime environment supplies PATH/LD_LIBRARY_PATH/ALICEVISION_ROOT. The actual native log locates its bundled aliceVision/share/aliceVision/config.ocio without an explicit OCIO variable.

Final profile deliberately overrides native correctEV=True to False and native EXR/AUTO output to PNG/sRGB. Downscale 2, multiband 1/5/10/0 and subdivision 0.8 are native defaults. The old downscale4 / multiband1/0/0/0 / subdivision0 diagnostic comparison profile is not used.

### MeshFiltering AV5M: actual argv receipt

```bash
aliceVision_meshFiltering --inputMesh /root/photo-cad/quality/surface-input/mesh.obj --keepLargestMeshOnly False --smoothingSubset all --smoothingBoundariesNeighbours 0 --smoothingIterations 5 --smoothingLambda 1.0 --filteringSubset all --filteringIterations 1 --filterLargeTrianglesFactor 60.0 --filterTrianglesRatio 0.0 --verboseLevel info --outputMesh /root/photo-cad/quality/native-av/filter5/mesh.obj --maxCoresAvailable 8 --maxMemoryAvailable 2147483648
```

### Final AV Texturing filtered: actual argv

```bash
aliceVision_texturing --input /root/photo-cad/quality/native-av/input/av5m/densePointCloud.usda --imagesFolder /root/photo-cad/work/runs/standard/cache/ExportImages/04e4975ded4d060cec562d2048414309ad4ae5e8 --normalsFolder '' --inputMesh /root/photo-cad/quality/native-av/filter5/mesh.obj --inputRefMesh '' --textureSide 8192 --downscale 2 --outputMeshFileType obj --colorMappingFileType png --unwrapMethod Basic --useUDIM True --fillHoles False --padding 5 --multiBandDownscale 4 --multiBandNbContrib 1 5 10 0 --useScore True --bestScoreThreshold 0.1 --angleHardThreshold 90.0 --workingColorSpace sRGB --outputColorSpace sRGB --correctEV False --forceVisibleByAllVertices False --flipNormals False --visibilityRemappingMethod PullPush --subdivisionTargetRatio 0.8 --verboseLevel info --output /root/photo-cad/quality/native-av/textured-native-correctEVfalse --maxMemoryAvailable 2147483648 --maxCoresAvailable 8
```

### Final AV Texturing refined: actual argv, тот же профиль

```bash
aliceVision_texturing --input /root/photo-cad/quality/native-av/input/av5m/densePointCloud.usda --imagesFolder /root/photo-cad/work/runs/standard/cache/ExportImages/04e4975ded4d060cec562d2048414309ad4ae5e8 --normalsFolder '' --inputMesh /root/photo-cad/quality/native-av/refined-input/refined-av.ply --inputRefMesh '' --textureSide 8192 --downscale 2 --outputMeshFileType obj --colorMappingFileType png --unwrapMethod Basic --useUDIM True --fillHoles False --padding 5 --multiBandDownscale 4 --multiBandNbContrib 1 5 10 0 --useScore True --bestScoreThreshold 0.1 --angleHardThreshold 90.0 --workingColorSpace sRGB --outputColorSpace sRGB --correctEV False --forceVisibleByAllVertices False --flipNormals False --visibilityRemappingMethod PullPush --subdivisionTargetRatio 0.8 --verboseLevel info --output /root/photo-cad/quality/native-av/textured-refined-native-correctEVfalse --maxMemoryAvailable 2147483648 --maxCoresAvailable 8
```

Оба native Texturing фактически завершились 29 ноября с exit0 и подтверждённым cleanup. Сравнение сохранённых argv подтвердило: различаются только inputMesh и OUT; SfM, 77 EXR, остальные научные и ресурсные аргументы одинаковы. Перед вторым запуском проверены полный readback адаптера и bit-exact parity шести ракурсов. Полные UV/material/geometry audits и содержательная приёмка приведены в отчёте GOAL; наличие команды само по себе таким доказательством не служит.
