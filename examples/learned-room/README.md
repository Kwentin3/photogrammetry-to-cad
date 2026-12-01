# Goal #52: повторение learned-опыта и открытого CAD

Из выдачи можно повторить оценку сохранённых PHOTO/GEOMETRY результатов и
регенерировать открытый STEP. Отдельно ниже дан рецепт нового inference и fit.
[Итог и фактические результаты](../../docs/reports/2026-12-01/learned-room.md),
[PHOTO: параметры и ограничения](../../docs/reports/2026-12-01/learned-photo-lines.md),
[GEOMETRY: выбор, pins и метод](../../docs/reports/2026-12-01/learned-geometry-candidates.md).
Исследовательский опыт выполнен; геометрия PARTIAL, физический масштаб unknown.

База разработки — PR #51, `616136c4ae24eb42396da67214e81c61574a5bb4`.
Его frozen A/B/C и benchmark не заменять. Для новых команд нужен **source #52
из поставки**, а не один checkout базового commit #51. Точный source snapshot,
runtime/env, input/weight SHA и результаты задаёт manifest выдачи.

## Частные входы и окружения

Private locators/receipts входят в delivery package; они сообщают реальные
пути к сырью, принятым fit и результатам. Фото, cloud, weights, STEP и private
locators в Git не включаются. История чата не нужна. В командах ниже:

| Переменная | Содержимое из private locators |
|---|---|
| `SCENE`, `IMAGES` | Исходная AV radialk3 scene и 77 JPEG 4160×3120, с manifest/SHA |
| `MODEL` | Проверенный original FULL_OPENCV COLMAP model #46; не undistorted K вместе с original JPEG |
| `CLOUD` | AV5M pre-mesh raw-fused-native.ply, 2 115 097 точек в исходных AV/PLY осях |
| `ACCEPTED_A` | Принятый #50 A: result.json, model.json и *-indices.npz |
| `A_DEPTH` | Принятый classical visibility-control result.json; не новый fit |
| `B0` | Frozen #50 B photo-lines-result.json |
| `PHOTO`, `GEO` | Корни сохранённых результатов #52; `GEO/actual/{first,second}` содержит inference.json и NPZ |
| `FIT1`, `FIT2` | `GEO/fit-first-v2`, `GEO/fit-second`: geometry.json, реальные *-indices.npz, support PLY, boundary OBJ |
| `PY_GEOM`, `BPY` | Принятый Windows geometry Python и отдельный B Python с native LIMAP core |
| `GEOMETRY_CV2` | Каталог принятого OpenCV для geometry Python, если он подключён через PYTHONPATH |
| `WORK` | Новая пустая папка вывода вне Git; не каталог принятой выдачи |

Geometry Python — среда `requirements-local.txt` из поставки. Принятая B-база
отдельная: Python 3.11, NumPy 2.2.6, SciPy 1.16.3, Pillow 12.3.0,
opencv-python 4.12.0.88, pylimap 2.0.0, pycolmap 4.2.0, pytlsd 0.0.2.
Не объявлять NumPy 2.4.6 geometry-среды источником B. Использовать фактические
freeze/locators; не обновлять общую среду ради повторения.

Все Windows блоки — **payload внутри общего managed executor**, с владельцем,
TTL и ограничением из его действующего README/policy. Для cloud/image fit —
один `heavy:goal52-*`, обычно TTL 120–180с; для JSON/help — обычный owner.
После timeout/unknown сначала проверить RunId/cleanup, не запускать дубль.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONPATH=$null  # BPY не наследует дополнительные пакеты geometry-среды
$FIT1 = "$GEO/fit-first-v2"
$FIT2 = "$GEO/fit-second"
```

## Frozen benchmark и R0

[benchmark.json](benchmark.json) фиксирует окно/regression и дверь/within-scene
transfer, training, mapping views и controls. Первые selection/holdout —
неизменные файлы [#50](../analytic-room/README.md); второй узел —
[door-selection.json](door-selection.json), [door-holdout.json](door-holdout.json).
Controls не подавать в новые detector/matching/fit и не использовать для tuning.
Их участие в старом SfM/dense не делает проверку внешней метрологией.

```powershell
& $BPY scripts/photo_lines.py --model $MODEL --images $IMAGES --selection examples/analytic-room/selection.json --output "$WORK/r0-lsd2080" --max-dim 2080 --diagnose-corner
```

Это LSD2080 и прямая native triangulation clicked wall_corner с углами,
condition, third-training и sensitivity ±12 original px; не neural arm.
Thresholds selector масштабируются относительно 1040, не подбираются заново.

## Точный replay принятого результата и новый RANSAC — разные операции

Быстрый replay #52 использует **принятые** geometry.json/*-indices.npz,
PHOTO candidates и модели. Assessment/CAD ниже не выбирают новую опору и
не запускают нейросеть или RANSAC. Для #50 A есть штатный SVD replay:

```powershell
$env:PYTHONPATH=$GEOMETRY_CV2
& $PY_GEOM scripts/fit_architectural_patch.py --cloud $CLOUD --scene $SCENE --selection examples/analytic-room/selection.json --out "$WORK/a-replay" --accepted-support-dir $ACCEPTED_A
```

У `fit_learned_planes.py` отдельного support-replay/SVD флага **нет**.
`--accepted-a` фиксирует общую контрольную A-опору для оценки, а не отменяет
новый RANSAC. Не выдавать повторный fit с той же seed за принятый fit:
на frozen pools реально наблюдался дрейф native RANSAC. Для точного принятого
CAD/оценки читать сохранённые `FIT1/FIT2`; команды fresh fit даны отдельно ниже.

## Новый PHOTO inference: только на выделенном Linux GPU runtime

Этот рецепт не создаёт аренду и не переносит прошлый бюджет на новый запуск.
Нужны действующие полномочия, владелец процесса/TTL, ресурсный предел,
наблюдение/адресная остановка и проверка сохранности до удаления runtime.
Выполненный опыт: готовый Python 3.11.13, PyTorch 2.7.1+cu126,
torchvision 0.22.1, RTX3090; без обучения, NVCC или пересборки CUDA.
Runtime digest и actual freeze — в выдаче и отчёте.

Для передачи достаточно двух native поднаборов. JSON списки генерируются
штатным PowerShell из frozen benchmark, без новой разметки и без runner:

```powershell
$env:PYTHONPATH=$null
$benchmark = Get-Content -LiteralPath examples/learned-room/benchmark.json -Raw -Encoding UTF8 | ConvertFrom-Json
New-Item -ItemType Directory -Path "$WORK/views" -Force | Out-Null
$windowNames = @($benchmark.first.automatic_mapping_training | ForEach-Object { 'IMG_20261126_' + $_ + '.jpg' })
$doorNames = @($benchmark.second.automatic_mapping_training | ForEach-Object { 'IMG_20261126_' + $_ + '.jpg' })
[IO.File]::WriteAllText("$WORK/views/mapping8.json", (ConvertTo-Json -InputObject $windowNames), [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText("$WORK/views/mapping7-door.json", (ConvertTo-Json -InputObject $doorNames), [Text.UTF8Encoding]::new($false))
& $BPY scripts/photo_lines.py --model $MODEL --images $IMAGES --view-list "$WORK/views/mapping8.json" --output "$WORK/prepare-first" --prepare-only
& $BPY scripts/photo_lines.py --model $MODEL --images $IMAGES --view-list "$WORK/views/mapping7-door.json" --output "$WORK/prepare-second" --prepare-only
```

Передать source #52, списки views, `prepare-first/input` и
`prepare-second/input` штатной параллельной передачей. Проверить manifest/SHA.
Это 8/7 фото и native subsets, 2150/2487 исходных sparse points; controls
в них отсутствуют. Не писать новый AV→COLMAP converter.

Следующие Bash команды выполняются внутри одного принадлежащего заданию job.
`SOURCE_GPU`, `INPUT1`, `INPUT2`, `VIEWS1`, `VIEWS2`, `PHOTO_WORK`,
`GEOMETRY_WORK` назначаются из remote locators; input содержит `images/` и `sparse/`.

```bash
cd "$SOURCE_GPU"
export PHOTO_WORK GEOMETRY_WORK
export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
export LIMAP_WEIGHTS_PATH="$PHOTO_WORK/weights"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
bash scripts/photo_lines_setup.sh
bash scripts/learned_planes_setup.sh
GPY="$PHOTO_WORK/venv/bin/python"
```

Setup: LIMAP/pycolmap/pytlsd wheels; DeepLSD `88c589d`, GlueStick `7d81673`,
hloc `a3e5731d7d3211bb0ea1eeaf8a759b705c154a02`. GEOMETRY дополнительно
закрепляет PxwPlanar `06c997dc22fa6d90c9e5629dd56c37db70e7e4a9`, MoGe fork
`8147f21883be489543e47e7a4d6134833ef992c7` и официальный checkpoint revision
`c09bd3361e64ff0dec473d6adc9456472e698d97`. Полные dependency/weight hashes
проверять по manifest и freeze. DeepLSD MD/WF и PxwPlanar weights MIT;
GlueStick/SuperPoint route имеет noncommercial internal research ограничения.
Не публиковать weights и не называть весь route коммерческим MIT-стеком.

1a, один изменяемый checkpoint при прежних config/selector/1040 и камерах:

```bash
"$GPY" scripts/photo_lines.py --model "$INPUT1/sparse" --images "$INPUT1/images" --selection examples/analytic-room/selection.json --output "$PHOTO_WORK/window-deeplsd1040" --detector deeplsd --weights "$LIMAP_WEIGHTS_PATH" --max-dim 1040
"$GPY" scripts/photo_lines.py --model "$INPUT1/sparse" --images "$INPUT1/images" --selection examples/analytic-room/selection.json --output "$PHOTO_WORK/window-deeplsd-wireframe1040" --detector deeplsd --deeplsd-checkpoint wireframe --weights "$LIMAP_WEIGHTS_PATH" --max-dim 1040
"$GPY" scripts/photo_lines.py --model "$INPUT2/sparse" --images "$INPUT2/images" --selection examples/learned-room/door-selection.json --output "$PHOTO_WORK/door-deeplsd1040" --detector deeplsd --weights "$LIMAP_WEIGHTS_PATH" --max-dim 1040
"$GPY" scripts/photo_lines.py --model "$INPUT2/sparse" --images "$INPUT2/images" --selection examples/learned-room/door-selection.json --output "$PHOTO_WORK/door-deeplsd-wireframe1040" --detector deeplsd --deeplsd-checkpoint wireframe --weights "$LIMAP_WEIGHTS_PATH" --max-dim 1040
"$GPY" scripts/photo_lines.py --model "$INPUT2/sparse" --images "$INPUT2/images" --selection examples/learned-room/door-selection.json --output "$PHOTO_WORK/door-lsd1040" --detector lsd --max-dim 1040
```

Последний classical detector control фактически выполнен на Windows BPY,
не нужно дублировать его на GPU, если принят его сохранённый результат.
1b запускается **без selection/target hints**. Выполнить команду для строк таблицы:

| INPUT / VIEWS | DETECTOR | MATCHER | ARM |
|---|---|---|---|
| INPUT1 / VIEWS1 | deeplsd | exhaustive | window-deeplsd-exhaustive |
| INPUT1 / VIEWS1 | deeplsd | gluestick | window-deeplsd-gluestick |
| INPUT1 / VIEWS1 | lsd | exhaustive | window-lsd-exhaustive |
| INPUT2 / VIEWS2 | deeplsd | exhaustive | door-deeplsd-exhaustive |
| INPUT2 / VIEWS2 | deeplsd | gluestick | door-deeplsd-gluestick |

```bash
"$GPY" scripts/photo_lines.py --model "$INPUT/sparse" --images "$INPUT/images" --view-list "$VIEWS" --output "$PHOTO_WORK/$ARM" --detector "$DETECTOR" --mapping "$MATCHER" --weights "$LIMAP_WEIGHTS_PATH" --max-dim 1040
```

Groups/BA отключены; SIFT/NN-ratio и point assistance общие. Native matching
routes меняют также SuperPoint descriptors/2D wireframe graph, не одни GNN weights.
Сохранить `mapping-lines.json`, native final_model, frontend/configs, env,
weights/SHA и логи. `LIMAP_WEIGHTS_PATH` экспортировать перед actual, не только
внутри setup: в v2.0 найден matcher cache-path gap; в исходном опыте GlueStick
лежал в default cache и вошёл отдельным проверенным supplement. Door LSD
automatic после sealed archive не запускался; не выдавать его за выполненную строку.

После выгрузки raw outputs naming/evaluation выполняется локально, по прежним
training и отдельным новым output dirs. Например:

```powershell
$env:PYTHONPATH=$null
& $BPY scripts/photo_lines.py --model $MODEL --images $IMAGES --selection examples/analytic-room/selection.json --associate-lines "$PHOTO/actual/window-deeplsd-gluestick/mapping-lines.json" --output "$WORK/window-gluestick-associated"
& $BPY scripts/photo_lines.py --model $MODEL --images $IMAGES --selection examples/learned-room/door-selection.json --associate-lines "$PHOTO/actual/door-deeplsd-gluestick/mapping-lines.json" --output "$WORK/door-gluestick-associated"
```

То же правило применяется к остальным raw arms. Near alternatives сохраняются;
фоновые tracks не считаются false автоматически. `--revalidate-result OLD_JSON
--output NEW_DIR` пересчитывает eligibility сохранённых пар без model inference;
нужен для historical pre-fix результатов. Принятые `*-validated` уже исправлены.

## Новый GEOMETRY inference и отдельный fresh fit

На том же native runtime, с теми же frozen параметрами для двух узлов:

```bash
"$GPY" scripts/learned_planes.py --images "$INPUT1/images" --benchmark examples/learned-room/benchmark.json --checkpoint "$GEOMETRY_WORK/weights/model.pt" --out "$GEOMETRY_WORK/actual/first" --node first
"$GPY" scripts/learned_planes.py --images "$INPUT2/images" --benchmark examples/learned-room/benchmark.json --checkpoint "$GEOMETRY_WORK/weights/model.pt" --out "$GEOMETRY_WORK/actual/second" --node second
```

В отличие от PHOTO здесь native detector получает resize исходной distorted
RGB-сетки; в AV5M переносится label membership через original AV projection.
Monocular depth/normals не назначают геометрии метрический масштаб.
Скачать inference.json/NPZ в новые каталоги `PRED1/PRED2` и показать labels;
затем локальный **новый RANSAC**. Для нового fit по уже сохранённому inference
можно назначить `PRED1=GEO/actual/first`, `PRED2=GEO/actual/second`:

```powershell
$env:PYTHONPATH=$GEOMETRY_CV2
& $PY_GEOM scripts/fit_learned_planes.py --cloud $CLOUD --scene $SCENE --images $IMAGES --selection examples/analytic-room/selection.json --predictions $PRED1 --accepted-a $ACCEPTED_A --a-depth $A_DEPTH --out "$WORK/fresh-fit-first"
& $PY_GEOM scripts/fit_learned_planes.py --cloud $CLOUD --scene $SCENE --images $IMAGES --selection examples/learned-room/door-selection.json --predictions $PRED2 --threshold 0.012 --out "$WORK/fresh-fit-second"
```

Fresh fit не перезаписывает `FIT1/FIT2`. Оценка принятой support/third visibility,
без refit, использует сохранённые indices:

```powershell
$env:PYTHONPATH=$GEOMETRY_CV2
& $PY_GEOM scripts/assess_learned_membership.py --cloud $CLOUD --scene $SCENE --images $IMAGES --selection examples/analytic-room/selection.json --predictions "$GEO/actual/first" --fit $FIT1 --out "$WORK/membership-first.json"
& $PY_GEOM scripts/assess_learned_membership.py --cloud $CLOUD --scene $SCENE --images $IMAGES --selection examples/learned-room/door-selection.json --predictions "$GEO/actual/second" --fit $FIT2 --out "$WORK/membership-second.json"
```

Сохранённые boundary OBJ/RETR_TREE включают компоненты и holes маски; это
границы segmentation, не автоматически установленные материальные рёбра.
CAD hole первого узла наследует ручной оконный контур, не learned topology.

## Общая оценка в original pixels

Replay всех17 сохранённых method/node combinations: 11 на окне и6 на двери,
5targets×3controls на каждый, итого255 строк. Snapshot —
[comparison-metrics.csv](comparison-metrics.csv); команды создают соответствующие
JSON/overlays заново. Missing/unevaluable и обе стороны finite distance
сохраняются. Нулевая восстановленная полнота даёт n/a, а не идеальную ошибку0.

```powershell
$env:PYTHONPATH=$GEOMETRY_CV2
& $PY_GEOM scripts/assess_analytic_patch.py --scene $SCENE --photos $IMAGES --holdout examples/analytic-room/holdout.json `
  --candidate "A-default=$ACCEPTED_A/result.json" --candidate "A-depth=$A_DEPTH" `
  --candidate "LSD1040=$B0" --candidate "LSD2080=$PHOTO/lsd2080/photo-lines-result.json" `
  --candidate "DeepLSD_MD=$PHOTO/window-deeplsd1040-validated/photo-lines-result.json" `
  --candidate "DeepLSD_WF=$PHOTO/window-deeplsd-wireframe1040-validated/photo-lines-result.json" `
  --candidate "Auto_Deep_Exhaustive=$PHOTO/window-deeplsd-exhaustive-associated/photo-lines-result.json" `
  --candidate "Auto_Deep_GlueStick=$PHOTO/window-deeplsd-gluestick-associated/photo-lines-result.json" `
  --candidate "Auto_LSD_Exhaustive=$PHOTO/window-lsd-exhaustive-associated/photo-lines-result.json" `
  --candidate "Observed_Union=$PHOTO/window-observed-union/candidate.json" `
  --candidate "PxwPlanar-hybrid=$FIT1/geometry.json" --out "$WORK/assessment-first"
& $PY_GEOM scripts/assess_analytic_patch.py --scene $SCENE --photos $IMAGES --holdout examples/learned-room/door-holdout.json `
  --candidate "LSD1040=$PHOTO/door-lsd1040-validated/photo-lines-result.json" `
  --candidate "DeepLSD_MD=$PHOTO/door-deeplsd1040-validated/photo-lines-result.json" `
  --candidate "DeepLSD_WF=$PHOTO/door-deeplsd-wireframe1040-validated/photo-lines-result.json" `
  --candidate "Auto_Deep_Exhaustive=$PHOTO/door-deeplsd-exhaustive-associated/photo-lines-result.json" `
  --candidate "Auto_Deep_GlueStick=$PHOTO/door-deeplsd-gluestick-associated/photo-lines-result.json" `
  --candidate "PxwPlanar-hybrid=$FIT2/geometry.json" --out "$WORK/assessment-second"
```

Observed union — только два исходных bottom pieces: расстояние до их finite
union и union интервалов, без соединяющего отрезка. Сравнивать coverage и
reverse p95 вместе с forward p95; ±12 original px — неопределённость разметки,
не допуск изготовления. Контрольные картинки не служат новой настройкой.

## Открытый CAD и редактирование

Нативный consumer прежний; сохранённые learned planes не подгоняются заново:

```powershell
$env:PYTHONPATH=$GEOMETRY_CV2
& $PY_GEOM scripts/learned_planes_to_cad.py --geometry "$FIT1/geometry.json" --template "$ACCEPTED_A/model.json" --out "$WORK/cad-input/surfaces.json"
& $PY_GEOM scripts/build_open_patch.py "$WORK/cad-input/surfaces.json" "$WORK/cad-surfaces"
& $PY_GEOM scripts/line_segments_to_cad.py --input "$PHOTO/window-observed-union/candidate.json" --out "$WORK/cad-input/observed.json"
& $PY_GEOM scripts/build_open_patch.py "$WORK/cad-input/observed.json" "$WORK/cad-observed"
& $PY_GEOM scripts/line_segments_to_cad.py --input "$PHOTO/door-deeplsd1040-validated/photo-lines-result.json" --out "$WORK/cad-input/door-md.json"
& $PY_GEOM scripts/build_open_patch.py "$WORK/cad-input/door-md.json" "$WORK/cad-door-md"
```

Ожидаемый accepted replay: surfaces — 2 Face, 1 Shell, 1 hole, 1 shared edge,
0 Solid; observed union — 5 отдельных Edge; дверь MD — 2 отдельных Edge.
Скрипт сам делает native STEP export/import_step и проверяет valid/topology/
bounds/area, сохраняя inspection.json. Раздельные вершины finite curves
намеренно не свариваются. 1 scene unit→1 nominal mm, identity transform;
физический масштаб и скрытые границы неизвестны, толщины не создаются.

Редактируемый источник — выданный `model.py` плюс parameters.json. Принятый
тест меняет один параметр t=.08, перемещая h0 вдоль h0→h1 в той же плоскости:

```powershell
$edited = Get-Content -LiteralPath "$WORK/cad-surfaces/parameters.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$vertexStart = @($edited.vertices.h0)
$vertexEnd = @($edited.vertices.h1)
$edited.vertices.h0 = @(for ($axis = 0; $axis -lt 3; $axis++) {
    $vertexStart[$axis] + .08 * ($vertexEnd[$axis] - $vertexStart[$axis])
})
[IO.File]::WriteAllText("$WORK/cad-input/surfaces-edited.json", ($edited | ConvertTo-Json -Depth 100), [Text.UTF8Encoding]::new($false))
& $PY_GEOM "$WORK/cad-surfaces/model.py" "$WORK/cad-input/surfaces-edited.json" "$WORK/cad-surfaces-edited"
```

Сверить inspection/topology/габариты и площадь с принятым отчётом; STEP сам
по себе не обещает историю построения. Для исходного accepted fit проверенная
площадь изменилась2.8939735→2.9640054 при сохранении topology.

## Учёт ручной работы и завершение

Унаследованы54 click-equivalents и15 semantic correspondences первого узла.
У двери30 training и30 control **endpoint entries**, но20 и21 уникальная
координата соответственно; отдельно6 semantic seeds GEOMETRY. Entries нельзя
выдавать за число реальных щелчков. PHOTO1a использует semantic correspondences;
1b не получает их на inference, но требует выбора камер/узла и последующего
naming/audit. Семантическое имя label и ручной CAD hole — отдельный вклад.

CLI/help перечисленных scripts фактически сверены. Быстрый replay готовых
моделей/оценки отличается от нового inference и свежего случайного fit.
Открыть итоговые overlays/STEP, сохранить manifests/weights/source/config/env/
receipts и проверить owner backup до остановки runtime. После завершения
убрать только свои процессы/временные ресурсы. Новая съёмка, контрольный размер
и принятие физической точности остаются отдельным продуктовым этапом.
