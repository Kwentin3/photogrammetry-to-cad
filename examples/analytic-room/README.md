# Аналитический узел комнаты: повторение опыта #50

Результат: две открытые смежные CAD-поверхности с исключённым полем окна,
отдельные конечные линии из фото, сравнение A/B/C. [Отчёт](../../docs/reports/2026-12-01/analytic-room.md),
[текущая запись](../../docs/goal-50.md). Масштаб unknown, точность комнаты PARTIAL.
Реальные координаты, JPEG, cloud, STEP и сравнительные виды — вне Git.

Рабочая база: `0f97f2e188bfa1404d935c392d09174f03be2870`. Helpers камер/ROI
неизменны из #42 `fcc38d557c0ab3c049e8af11c68cc31c1424217b`, tracks — из #46
`c84f8906dbc479ca358c4fa83d053c31bf67a062`. PR не требуется вливать для рецепта.
Python 3.11: существующий `requirements-local.txt`; для B отдельно готовые
wheels pylimap2.0.0, pycolmap4.2.0, pytlsd0.0.2, OpenCV4.12.0. Полный
Meshroom/runtime/GPU для повторения аналитических этапов не нужен.

## Входы и переменные

Пути предоставляет private `input-locations.json` из выдачи владельцу;
история чата не нужна. `WORK` — новая папка вне Git. Существующие результаты
не перезаписывать. Большие файлы прежних запусков читаются без изменений.

- `SCENE`: исходная AV radialk3 scene, SHA 9c3d3d67… из отчёта.
- `IMAGES`: 77 исходных JPEG 4160×3120 с manifest.
- `MODEL`: проверенный **original FULL_OPENCV** COLMAP text model #46,
  cameras.txt/images.txt/points3D.txt со всеми взаимными ссылками.
- `ACCEPTANCE`: прежний camera-acceptance.json #46 (эталонные SHA фото/scene).
- `CLOUD`: AV5M pre-mesh raw-fused-native.ply, SHA031b5ad4…, 2 115 097 точек.
- `CLOUD_MANIFEST`: manifest.json owner-копии этого 5M запуска.
- `ACCEPTED_A`: принятые result.json и два *-indices.npz из выдачи; нужны для
  точного replay выбранного результата, не для нового RANSAC.
- `PY`: Python из существующего geometry-venv; `BPY`: отдельный Python B.
- `BASEPY`: системный Python3.11 с принятой B-базой NumPy2.2.6,
  SciPy1.16.3, Pillow12.3.0 и OpenCV4.12.0.88. Это отдельная от geometry база.

Ниже содержимое managed-команд. На Windows весь блок выполняется **внутри**
общего agent-exec.v3 с владельцем/TTL по глобальному README исполнителя.
Для A/B/CAD owner `heavy:goal50-*`, timeout120–180; один heavy. Другие блоки
owner `goal50-*`, timeout60–90. После timeout проверить RunId и cleanup до повтора.
Числовые общие лимиты принадлежат policy исполнителя, не этому рецепту.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
& $PY scripts/audit_analytic_inputs.py --scene $SCENE --images $IMAGES --sparse $MODEL --acceptance $ACCEPTANCE --cloud $CLOUD --cloud-manifest $CLOUD_MANIFEST --selection examples/analytic-room/selection.json --out "$WORK/input-audit.json"
```

Аудит проверяет реальные проекции всех поз, взаимные tracks, каждый JPEG и
привязку raw PLY к прежнему manifest. Он не определяет метрический масштаб.
При несовпадении остановить сравнение, не исправлять камеру молча.

## A: новая подгонка или точное повторение

```powershell
& $PY scripts/fit_architectural_patch.py --cloud $CLOUD --scene $SCENE --selection examples/analytic-room/selection.json --out "$WORK/a-replayed" --accepted-support-dir $ACCEPTED_A
```

Replay заново выбирает ROI/train/holdout, проверяет их совпадение с принятой
опорой и входные SHA, пересчитывает SVD без нового случайного выбора. Он точно
повторил принятые поверхности/рёбра/метрики. Сохранить result/model/indices.
Без `--accepted-support-dir` выполняется **новый RANSAC**; при той же seed
зафиксирован дрейф поддержки, его результат не выдавать за старую модель.
`--depth-selection` — отклонённая итерация nearest-depth #42; не default.
Отдельный известный fixture: `python scripts/fit_architectural_patch.py --fixture`.

## B: линии непосредственно из фото

Установка и особенности upstream — в [B notes](../../docs/reports/2026-12-01/photo-lines-tool-notes.md).
Отдельный venv использует NumPy/SciPy/OpenCV из принятой **системной** Python
среды. `--system-site-packages` наследует base interpreter, а не зависимости
другого venv; geometry среда здесь не объявляется источником пакетов B:

```powershell
& $BASEPY -m venv --system-site-packages "$WORK/lines-venv"
$BPY = "$WORK/lines-venv/Scripts/python.exe"
& $BPY -m pip install --only-binary=:all: pylimap==2.0.0 pycolmap==4.2.0 pytlsd==0.0.2
& $BPY scripts/photo_lines.py --model $MODEL --images $IMAGES --selection examples/analytic-room/selection.json --output "$WORK/b"
```

Если исходная среда не содержит эту базу, использовать отдельный venv и
совместимые закреплённые версии из фактического freeze; не менять geometry-venv
ради B. Точные фактические версии и installed freeze
сохранены в private выдаче. Для чистого окружения согласовать совместимые
NumPy/OpenCV зависимости, не объявлять произвольный новый набор проверенным.
Скрипт выполняет небольшой native fixture и реальные три training;
сохраняет actual LSD candidates, K/разрешения, пары и ограничения сегментов.
Ни dense, ни A на вход B не передаются. Freeze A/B до открытия holdout.

## C и общая проверка

```powershell
& $PY scripts/combine_analytic_contour.py --a-dir "$WORK/a-replayed" --photo-lines "$WORK/b/photo-lines-result.json" --out "$WORK/c"
& $PY scripts/assess_analytic_patch.py --scene $SCENE --photos $IMAGES --holdout examples/analytic-room/holdout.json --a "$WORK/a-replayed/result.json" --b "$WORK/b/photo-lines-result.json" --c "$WORK/c/result.json" --out "$WORK/assessment"
```

C фиксирует проекционные смещения и каждое продление finite segment. Оно
не доказывает отсутствующее наблюдение или структурный проём. Оценка выдаёт
все targets×views, в том числе missing/outside, проекции в исходные distorted
фото и двусторонние finite distances. Сравнивать coverage вместе с px.
Порог ±12 px — неопределённость ручной контрольной разметки, не допуск качества.

## Открытый CAD

```powershell
& $PY scripts/build_open_patch.py "$WORK/a-replayed/model.json" "$WORK/cad-a"
& $PY scripts/build_open_patch.py "$WORK/c/model.json" "$WORK/cad-c"
& $PY "$WORK/cad-c/model.py" "$WORK/cad-c/parameters.json" "$WORK/cad-c-regenerated"
```

Для проверки редактирования использовать отдельную копию parameters.json:
`h0(t) = h0 + t*(h1-h0)`, один параметр t=.08. Это перемещает ровно одну
вершину в той же плоскости; не менять произвольно только global X наклонной
грани. Сравнить площадь/габариты/topology и регенерацию скопированным Python.
Ожидаемые actual результаты — в [CAD notes](../../docs/reports/2026-12-01/open-cad-notes.md).

Вход `open-patch-v1`: `vertices`, `faces[{id,outer,holes}]`, необязательные
`edges[{id,vertices}]`, `scale={status:unknown,nominal_mm_per_scene_unit:1}`,
identity `scene_transform`, provenance/unknowns. Shared ids определяют
общее ребро; consumer сверяет native топологию. Для B partial-выхода
четыре selected endpoints превращаются в четыре отдельных Edge, не Wire.
Готовые B/A/C модели и исходные параметры входят в выдачу владельцу.

После повторения открыть actual сравнения и STEP, проверить сохранность
нужных результатов, затем убрать только свои временные окружения. Этот
рецепт не создаёт оплачиваемые ресурсы или разрешение на новый фотограмметрический
прогон. Новая съёмка/масштаб/пригодность требуют отдельной продуктовой проверки.
