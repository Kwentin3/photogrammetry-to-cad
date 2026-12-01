# Повторение пространственных опытов Goal #54

Рецепт связывает четыре самостоятельных native метода с существующими
фотограмметрией и CAD. Это исследовательская поставка: автоматическая полная
модель объекта и метрическая точность не обещаны.
[Фактический результат](../../docs/reports/2026-12-01/spatial-reconstruction.md),
[границы и состояние](../../docs/goal-54.md).

## Данные и среды

`benchmark.json` — неизменяемый выбор источников, raw crop, train/control
фотографий и параметров пространственного split. Его SHA-256:
`c5c88049f5ebcb109390c3b341cc2e5933356f0d3cb9f1de84f5e8caa06e1d0b`.
Использовать фактический manifest для проверки; фото, облака, веса и частные
пути в clone отсутствуют. Для новой съёмки нужен собственный benchmark,
а не подмена frozen файла этого опыта.

На Windows контрольные JSON должны сохранять байты Git: CRLF-конверсия
меняет SHA даже при одинаковом содержимом. Для отдельного воспроизведения
используйте штатный `git clone --config core.autocrlf=false URL REPO` и
зафиксированный commit поставки. Исходники из архивной выдачи уже имеют
канонические байты. Не меняйте настройки параллельной рабочей копии и не
переписывайте manifest под случайно изменённые окончания строк.

Переменные ниже обозначают абсолютные пути, предоставленные владельцем:

| Переменная | Смысл |
|---|---|
| `REPO` | Корень этой поставки |
| `WORK` | Новый каталог результатов вне Git |
| `CLOUD_A`, `SCENE_A` | Исходные Dice Meshing_1.ply и StructureFromMotion_1.json |
| `CLOUD_B`, `SCENE_B` | Прежние AV5M raw-fused-native.ply и scene.json комнаты |
| `PY_GEOM` | Существующий geometry Python с Open3D, NumPy, SciPy, build123d |
| `RUN` | Один корень удалённого GPU-задания; не постоянное хранилище |

В actual локально использовались Python 3.11, Open3D 0.20.0 и build123d 0.13.
Точные freeze сохраняются с результатами; не обновлять общую среду ради
исторического повторения. На Windows все блоки PowerShell ниже являются
payload общего managed executor с владельцем и явным TTL из его действующего
README/policy. Geometry fit — один heavy запуск, без обхода лимитов.
Linux-команды также выполняются в рамках согласованной аренды, под native
TTL/process group и с доступными логами; возврат SSH не доказывает завершение.

## Подготовка облаков

Existing AV camera/ROI owners сохраняют исходную систему координат. Скрипт
не подгоняет плоскости и не получает эталонную сегментацию:

```powershell
& $PY_GEOM "$REPO/scripts/prepare_spatial_benchmarks.py" --node A `
  --cloud $CLOUD_A --scene $SCENE_A `
  --benchmark "$REPO/examples/spatial-reconstruction/benchmark.json" `
  --out "$WORK/inputs/A"
& $PY_GEOM "$REPO/scripts/prepare_spatial_benchmarks.py" --node B `
  --cloud $CLOUD_B --scene $SCENE_B `
  --benchmark "$REPO/examples/spatial-reconstruction/benchmark.json" `
  --out "$WORK/inputs/B"
```

Выход каждого набора: train/holdout/raw-crop PLY, source-indices NPZ и manifest.
В модели и fit передаётся только train. Holdout остаётся вне GPU-входа.
RGB исходных облаков равномерно белый; его нельзя называть текстурой фото.
Подготовленные prompts и transforms сохраняются до первого предсказания.

## Четыре фактических маршрута

| Маршрут | Подробный native рецепт и знания |
|---|---|
| NerVE | [Cloud wireframe](../../docs/reports/2026-12-01/cloud-wireframe.md): official source/checkpoints, native 64³ preprocessing, CUDA toolchain, inference/postprocess, точное обратное bbox-преобразование. `cloud_wireframe_export.py` сохраняет связи, isolated nodes и исходные сегменты без cleaner/closing. |
| Point-SAM → analytic fit | [Cloud surfaces/CAD](../../docs/reports/2026-12-01/cloud-surfaces-cad.md): setup/run, native mean/max-radius normalization, RGB/255, frozen prompts, сохранение всех трёх масок и native argmax. `cloud_surfaces_fit.py` использует existing plane/intersection owners; convex support не становится измеренной границей. |
| CAD-Recode → native CadQuery | Тот же [отчёт](../../docs/reports/2026-12-01/cloud-surfaces-cad.md): native FPS-order, exact 256 XYZ/source IDs, 257-position context trace, greedy decode, end-marker/truncation, отдельная безопасная Linux CPU-среда. Generated code не выполняется на GPU или Windows. |
| PlanarSplatting | [Structural room](../../docs/reports/2026-12-01/structural-room.md): fixed COLMAP, local pinned Metric3D, native sparse depth alignment, EGL, 5000-step optimization и merge. Для A действует только [заранее выбранный Sim3](planarsplat-A-frame.json), с обязательным inverse на выходе. |

Среды методов независимы: NerVE Torch 1.12/CUDA 11.3, Point-SAM и
PlanarSplatting Torch 2.3.1/CUDA 12.1, CAD-Recode Torch 2.5.1/CUDA 12.4.
Один GPU job за раз, affinity 6 CPU, MAX_JOBS=2. Нельзя считать наличие CUDA
runtime доказательством наличия nvcc или рабочего graphics/EGL.

Перед expensive генерацией CAD native FPS проверен на реальных входах без
модели. Open3D FPS возвращает выбранное множество в source-order; Qwen
получает native iterative FPS-order. Здесь применяется неизменённый официальный
PyTorch3D naive FPS CPU reference, а не собственная замена модели.

Сгенерированную программу сначала читают и сверяют по SHA. В actual она
выполняется в отдельном native Docker без сети, под non-root, readonly root,
cap-drop, CPU/memory/pids/TTL limits; вход readonly, отдельный выход writable.
`cloud_cad_execute.py --check-only` проверяет разрешённую форму исходника,
но AST-проверка не заменяет этот sandbox. Native CadQuery не переписывается
на build123d. STEP/export/readback не доказывают соответствие предмету.

## Непосредственная оценка 3D

Для A оценка полного actual mesh:

```powershell
& $PY_GEOM "$REPO/scripts/assess_surface_observations.py" `
  --surface "$WORK/result-A/scene.stl" --data-dir "$WORK/inputs/A" `
  --benchmark "$REPO/examples/spatial-reconstruction/benchmark.json" `
  --support-radius 0.001857064 --out "$WORK/result-A/spatial-assessment.json"
```

Для B полный native mesh сохраняется, сравнение с crop явно региональное:

```powershell
& $PY_GEOM "$REPO/scripts/assess_surface_observations.py" `
  --surface "$WORK/result-B/scene.ply" --data-dir "$WORK/inputs/B" `
  --benchmark "$REPO/examples/spatial-reconstruction/benchmark.json" `
  --support-radius 0.012 --regional --scene $SCENE_B `
  --out "$WORK/result-B/spatial-assessment.json"
```

Для A из полного фотографического поля (PlanarSplatting) тот же явный
`--regional` ограничивает только выборку сравниваемой площади frozen bbox
исходного предмета. Полный mesh не обрезается, доля площади вне bbox
сообщается отдельно. Это не силуэт или эталонная object segmentation.

Эти радиусы — раскрытые настройки согласия с наблюдениями, не допуск
изготовления. A использует 1% extent, B — принятый порог прежних опытов.
Проверяются reserved → finite surface и area samples → raw observations;
доля площади вне общей области B показана отдельно. Среднее NN только в
одну сторону не заменяет эту оценку. Пустой результат имеет `null`/missing,
а не нулевую ошибку. Для исходных рёбер и прежних target labels сохраняется
существующий finite/photo assessor #50/#52, без смешивания несопоставимых чисел.

Native STEP можно представить inspection mesh без новой подгонки:

```powershell
& $PY_GEOM "$REPO/scripts/step_to_inspection_mesh.py" `
  --step "$WORK/result-A/model.step" --out "$WORK/result-A/surface.stl" `
  --tolerance 0.00001
& $PY_GEOM "$REPO/scripts/preview_surface_observations.py" `
  --surface "$WORK/result-A/surface.stl" --observed "$WORK/inputs/A/raw-crop.ply" `
  --out "$WORK/result-A/comparison.html" --title 'A: поверхности и наблюдения'
```

HTML — самостоятельная интерактивная фигура с actual geometry и фиксированной
выборкой наблюдений, без CDN и автоматического запуска браузера. Для инженерной
приёмки дополнительно нужны осмотр с разных сторон, конечные границы/проёмы,
пропуски, ручные действия, происхождение ограничений и native CAD topology.

Постоянная выдача должна сохранять source identity, raw/native outputs,
transforms, prompts, generated source, STEP и diagnostics вместе с manifest.
До verified backup аренду удалять нельзя; после backup нельзя держать GPU
ради отчёта или публикации PR. Новые расходы требуют своего действующего допуска.
