# Штатные опыты качества комнаты

Рецепты исследования, а не обязательная последовательность обработки.
Результаты и принятый процесс ведутся в единственной
[записи GOAL](../../docs/reports/2026-11-29/room-quality-program.md).
Базовый AV5M/correctEV=false и просмотр находятся в
[предыдущем примере](../room-native-improvement/README.md).
Исходные фотографии, камеры, карты глубины и результаты остаются вне Git.
Метрический масштаб неизвестен, CAD сюда не входит.

Команды ниже предназначены для Linux amd64 внутри ограниченного job
существующего оператора. До запуска нужны выделенные CPU/RAM/GPU, срок,
наблюдение, адресная остановка дерева и место для проверенного backup.
Оплачиваемая работа выполняется в пределах действующего разрешения владельца.
Каждый OUT новый; незавершённый конфликтующий запуск не дублируется.
Windows-клиент использует общий managed executor из AGENTS.md.

## Входы и версии

Точный повтор требует сохранённых 77 оригиналов, raw depth/sim, SfM с 77
позами, native AV5M OBJ/raw PLY и импортированной OpenMVS сцены. У сцены
из этого опыта SHA `ba1aee65fabc970eed4859fe1cfd1cba1df306236a316259878769ebc0fd356c`;
пути изображений относительны к cwd. Проверять все 77 файлов из конкретного
рабочего каталога. Нельзя смешивать K оригиналов и выпрямленных изображений.

Meshroom/AliceVision — [configs/runtime-2026.json](../../configs/runtime-2026.json),
архив SHA `4ca3cfb0898b8000def4e68d513468a199b948329b63cdb6b257e427d295163b`.
OpenMVS v2.4.0, source `58117204c86bbb11a0b25b26a8987676cf11274d`, Ubuntu ZIP
SHA `7104ae1ddd6ca38fbca9e0e4a70b20af59e21e0b497eb7181c864fbf38ca8d00`.
RefineMesh SHA `627ba05bb972f3f50472e316ffb45cc9328167256098baf843826e038553f1b8`,
TextureMesh SHA `c89459618940437abd36f805e5b97db6c6eaa02a5cc302162588c5b4a764d409`.
Перед native вызовом проверить SHA/help/ldd и использовать пустой cfg.
Ядра не компилировать и не патчить.

## R2: RefineMesh и native AV фотографические текстуры

AV OBJ имеет оси, отличные от SfM: `diag(1,-1,-1)` применяется только к
копии mesh, камеры не отражаются. `transform_obj.py` проверяет exact AV5M
SHA и меняет только знаки y/z, сохраняя каждый индекс/порядок граней и
остальные байты. Open3D reader с JoinIdenticalVertices для этой конверсии
не используется. BIN, PYTHON, SCENE, MESH, RECIPE и новый OUT задаёт оператор;
cwd должен разрешать относительные пути сцены.

```bash
set -euo pipefail
test ! -e "$OUT"
mkdir -p "$OUT"
: > "$OUT/empty.cfg"
export OMP_NUM_THREADS=8 OMP_THREAD_LIMIT=8 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 20971520
"$PYTHON" "$RECIPE/transform_obj.py" "$MESH" "$OUT/av5m-sfm.obj" --report "$OUT/conversion.json"
# Ожидаемый output SHA097b76e920fa66d0767c84641f74ce32c9d2086ce0383d2cf393639675fa1f2c
timeout -k 10s 1500s "$BIN/RefineMesh" -w "$OUT" -c "$OUT/empty.cfg" \
 -i "$SCENE" -m "$OUT/av5m-sfm.obj" -o "$OUT/refined.mvs" \
 --archive-type 1 --export-type ply --verbosity 3 --max-threads 8 \
 --resolution-level 1 --min-resolution 640 --max-views 4 --scales 1 \
 --decimate 1 --close-holes 0 --ensure-edge-size 0 --max-face-area 0 \
 --planar-vertex-ratio 0 --reduce-memory 1
```

Общий срок 1800 s, CPU 8 / AS 20 GiB. Actual Refine сохранил 1190575
вершин / 2370066 граней; локальная польза не исправила потолок. OpenMVS
TextureMesh трижды завершился SIGSEGV (139), причина UNKNOWN. Его повторные
запуски не входят в принятый путь; команда не выдана как работающий consumer.

Для текстур выбран штатный AliceVision Texturing. Два geometry inputs:
native AV5M → native MeshFiltering smooth5 и отдельно actual refined PLY.
Точные argv, включая пустые аргументы, находятся в [native-argv.md](native-argv.md).
Native MeshFiltering использует defaults smoothing 5 / lambda 1 / all /
boundariesNeighbours 0 / filtering 1 / all / factor 60 / ratio 0 /
keepLargest False. Actual filter занял 23.869 s: внутренний native mesh
1166502 vertices /2369978 faces, literal OBJ1190408 v /2369978 f,
Open3D reader1190400 vertices. Эти inventories относятся к разным границам;
normal/UV seams могут дублировать экспортированные вершины. Удалены88 граней,
совпадающие позиции объединены самим native owner. Topology не обещана.

Final Texturing: native downscale 2, multiband 1/5/10/0, subdivisionTargetRatio
0.8 и остальные defaults. Явные overrides: **correctEV=False** — принятая
правка цвета этой комнаты; **PNG + outputColorSpace=sRGB** — формат выдачи
вместо native EXR/AUTO. WorkingColorSpace=sRGB, Basic unwrap, UDIM=True,
forceVisibleByAllVertices=False и PullPush совпадают с native defaults.
Старый однофакторный профиль downscale 4 / multiband 1/0/0/0 / subdivision 0
сохранял сравнимость прежнего color experiment; final route его не наследует.
CPU 8, native memory hint 2147483648 bytes, AS 32 GiB, native timeout 2100 s,
outer job 2160 s. Memory hint не ограничивает RSS всего процесса.

Texturing читает AV5M densePointCloud.usda с SHA
`f1157ac53b9e7109b7d32b2714cb06bcf93b8ac20ab10dbfe31ad476ff528965`
и его referenced densePointCloud_landmarks.usdc с SHA
`489a612a33305881616de92c9dafcb045bc12b4fb2276a1c8aab82263c53ecea`.
USDA совпадает с прежним color experiment, USDC берётся из AV5M.
Те же 77 EXR ExportImages viewid / halfFinite / evCorrection=False:
target PINHOLE 4160×3120, fx=fy=1638.0892854272124,
principal=(2078.5628272138083,1551.8927658336388). Это штатно выпрямленные
исходные фото, не cropped OpenMVS PNG. Частный transfer manifest фиксирует
имена, размеры и SHA каждого EXR; перед запуском проверяется весь набор.
При восстановлении использовать native ExportImages с исходным SfMColorizing
и тем же IntrinsicsTransforming target, не собственный image converter.

Для refined consumer нужна ещё одна **смена внешнего frame**, а не формата.
Pinned AV Mesh::load применяет D=diag(1,-1,-1) к любому input mesh, включая PLY;
Mesh::save применяет D обратно. Поэтому convertMesh load+save даёт D²=I и не
превращает SfM PLY в правильный внешний AV input. Камеры остаются неизменными.
`sfm_ply_to_av_ply.py` использует только Open3D 0.20.0 native PLY read →
TriangleMesh.transform(D) → binary PLY write; source hard SHA/counts,
свежие output/report, полное точное readback XYZ/face indices/order и
source SHA до/после. Никаких merge, cleaning, smoothing, ICP или нового OBJ writer.

```bash
# Отдельный Open3D env; CPU 2 / AS 8 GiB / whole job TTL 180 s.
mkdir -p "$OUT"
python sfm_ply_to_av_ply.py "$REFINED_SFM_PLY" "$OUT/refined-av.ply" \
 --report "$OUT/refined-frame.json"
```

Actual source `0fb5b22e8051a68d9960b80568262f62478b21581c0ce56cdec5e0e3b1ca7c73`
дал output `bb2275e388b09d7265adc83a77cee9a221a53ca76fe5240c49f20691cce84b5c`:
1190575 / 2370066, max coordinate error 0, все faces/order и source SHA сохранены.
Шесть fixed-view ray caches дали bit-exact parity. Это допуск frame adapter,
не приёмка текстур. XYZ/vertex normals/colors поддержаны Open3D; в actual input
normals/colors отсутствовали. UV/triangle normals при наличии вызывают отказ;
arbitrary PLY properties/material metadata не сохраняются и не аудируются.

Первый final AV Texturing использует filtered OBJ SHA
`088b963d42f0384d5875ff2a3894b55a43c97a9386ab16dd34a87e37a793df88`,
второй — проверенный refined AV PLY bb2275…; одинаковые SfM, EXR и параметры.
Наличие argv не доказывает завершения: actual receipt и меняющиеся результаты
ведутся только в [каноническом отчёте](../../docs/reports/2026-11-29/room-quality-program.md).
После native subdivision/UV возможны новые vertices/faces: сравнивать actual
поверхность в общем SfM frame, сохранность проёмов и фото, а не требовать
побайтового равенства OBJ. Сохранять OBJ/MTL/все atlases и проверять ссылки,
цвет, geometry, пропуски и новые ложные поверхности до удаления GPU.

## R3: парный фильтр и fusion

[native-argv.md](native-argv.md) сохраняет фактические аргументы обоих плеч.
Меняются только пороги 3/4→2/3 и пути плеч. Новые пустые каталоги обязательны:
native может повторно использовать существующий nmod. Четыре последовательных
batches start0/24/48/72, size24; всем доступны полные исходные карты соседей.
Каждое плечо даёт 77 depth EXR + 77 sim EXR + 77 nmod PNG. nmod — число
согласованных карт. Fusion: 50M input/5M output/seed42, сохранить raw cloud.
CPU8/AS20GiB; срок фильтра180s/batch и fusion900s/arm. SimMap веса могут
измениться и при прежней depth; рост числа точек не доказывает качество.

Готовый `../room-native-improvement/render_mesh.py` строит последовательные
кэши: для AV OBJ оставить default `--mesh-frame av-obj`, для уже SfM geometry
указать `--mesh-frame sfm`. Сравнение двух AV fusion использует существующий
`compare_fusion.py` с `--baseline-label "control 3/4"` и
`--candidate-label "candidate 2/3"`. Камеры, лучи и фотографии проверяются по SHA.
Сечения имеют полные общие границы; это угловые полосы, не метрические срезы.

## R4: один обратимый SOR

```bash
# Отдельный Open3D0.20.0 / NumPy2.4.6 / Pillow12.2.0 env; CPU2/AS8GiB/600s
python clean.py --source "$RAW_FUSED_AV5M" --out "$SOR_NEW"
```

Один `remove_statistical_outlier(20,3.0)`, без sweep. Адаптер проверяет exact
raw SHA и 2115097 точек; сохраняет kept/removed PLY, исходные индексы и
полное непересекающееся разбиение с точным readback координат. Пропуски он
не достраивает; редкие настоящие детали тоже могут удаляться. Сетка по kept
в этом опыте не строилась. Улучшение старой mesh от такого файла не следует.

## R5: независимые камеры

Отдельный Python с `pycolmap-cuda12==4.2.1`, `has_cuda=True`, NumPy2.4.6 и
Pillow12.2.0. Это новый solve исходных JPEG без AV поз, K или sparse tracks.
Linux runtime должен пройти ldd; в нашей среде потребовались готовые
системные libSM/libICE и их зависимость x11-common.

```bash
python independent_sfm.py --images "$ORIGINAL_77" --out "$REHEARSAL" --rehearsal
timeout -k 10s 1200s python independent_sfm.py --images "$ORIGINAL_77" \
 --manifest "$REHEARSAL/manifest.json" --out "$SPARSE_NEW"
```

CPU8/AS20GiB, mapper native1000s, пустая DB/OUT. SINGLE/SIMPLE_RADIAL,
native EXIF/default focal, 2400px/8192 features, exhaustive matching, seed42.
Внешний matching8, внутренний RANSAC1: сочетание8/8 native отклоняет.
Число камер не доказывает их правильность. Сравнение допускает одну общую
Sim3 по именам камер, без локального ICP; новые dense/textures требуют
собственного фактического запуска и приёмки.

## R5: ограниченный DA3 depth

Исходники DA3 `3d835ec1a5802d64a8b8b15f817a1ab54809bfe4`, HF BASE revision
`f4a6c9b3c95e41c82048423d3493a81ec3fa810e`; source/weights/config SHA в отчёте.
Отдельный Python3.11, готовые Torch2.8.0/torchvision0.23.0 cu128 wheels.
[requirements-da3-linux.txt](requirements-da3-linux.txt) — actual Linux freeze.
Только moviepy1.0.3/evo1.34.0/antlr4-python3-runtime4.9.3 упаковывались из
pure Python sdists; остальные пакеты пришли готовыми wheels. Addict2.4.0
добавлен после реального import failure upstream. Не устанавливать проект
целиком с UI/gsplat/xformers; не менять Meshroom Python и не собирать ядра.

Подготовка отдельного окружения обычным pip, внутри выделенного setup job:

```bash
env -u PYTHONPATH -u LD_LIBRARY_PATH python3.11 -m venv "$VENV"
"$VENV/bin/python" -m pip install --only-binary=:all: \
 torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu128
CC=/bin/false CXX=/bin/false CUDACXX=/bin/false "$VENV/bin/python" -m pip install \
 --only-binary=:all: --no-binary=moviepy,evo,antlr4-python3-runtime \
 -r requirements-da3-linux.txt
```

Freeze закрепляет фактические версии; готовые wheels и три разрешённых pure
Python упаковки не являются компиляцией CUDA. Source берётся из
[закреплённого commit](https://github.com/ByteDance-Seed/Depth-Anything-3/tree/3d835ec1a5802d64a8b8b15f817a1ab54809bfe4),
config/weights — из [закреплённой HF revision](https://huggingface.co/depth-anything/DA3-BASE/tree/f4a6c9b3c95e41c82048423d3493a81ec3fa810e).
Перед inference сверить их SHA из отчёта.

Нужен частный INPUTS_JSON с SHA/order и K/E восьми undistorted2080×1542 видов;
holdout093730 не поступает модели. CPU preflight обязателен до GPU:

```bash
export PYTHONPATH="$SOURCE/src" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OMP_NUM_THREADS=4 OMP_THREAD_LIMIT=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 25165824
timeout -k 10s 90s "$VENV/bin/python" da3_infer.py --inputs "$INPUTS_JSON" \
 --images "$UNDISTORTED_IMAGES" --model "$MODEL" --output "$PREFLIGHT_NEW" --preflight-only
timeout -k 10s 600s "$VENV/bin/python" da3_infer.py --inputs "$INPUTS_JSON" \
 --images "$UNDISTORTED_IMAGES" --model "$MODEL" --output "$DA3_NEW"
```

CPU2 affinity для всего дерева, четыре native threads внутри неё; AS24GiB,
outer660s, отдельное GPU окно/allocator0.90. Для actual GPU видим; окружение
AV очищено до задания собственного PYTHONPATH. Native1008×742 — resize,
K масштабируются, E сохраняются; оригинальные4160px с этими K несовместимы.
После завершения процесса проверяются полный official NPZ и raw NPZ, все
arrays/shapes/K/E/finite depths: exporter асинхронный. Confidence и гладкая
стена не доказывают достоверность. NPZ сам по себе не готовое fusion cloud.

В каждом опыте сохранять точный argv, SHA, версии, stdout/stderr, ресурсы,
exit/status и подтверждение остановки дерева. Продуктовая приёмка сверяет
фотографии, проёмы, редкие детали и потери по комнате, отдельно от количества
точек или успешности выполнения команды.
