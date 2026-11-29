# Воспроизведение проверки комнаты

Этот пример сохраняет фактические параметры native Meshing и небольшие
скрипты сравнения из [отчёта](../../docs/reports/2026-11-28/room-native-improvement.md).
Он привязан к одной частной съёмке из 77 кадров и шести закреплённым камерам.
Фото, depth maps, облака, сетки, доступы и платные ресурсы в Git не входят.
Текущую готовность результатов следует читать в отчёте.

Git нормализует текстовые окончания строк по правилам репозитория. Для
`compare_clouds.py` опубликованная копия отличается от выполненной только
CRLF → LF; равенство содержимого после этой замены и AST проверено. SHA
исполненных байтов остаётся в частном receipt анализа; он не подменяется
SHA нормализованного файла. JSON сохраняют те же argv независимо от форматирования.

## Входы и окружение

Для AliceVision используется полный закреплённый runtime из
[runtime-2026.json](../../configs/runtime-2026.json). Его архив хранится отдельно.
Владелец предоставляет filtered depth maps, соответствующие SfM USDA/USDC
и сохранённый SHA-манифест 233 файлов. JSON в этом примере — точные argv
выполненного опыта с путями `/root/photo-cad/`; это не универсальный preset.
Между двумя argv различаются только выходной `maxPoints` и пути вывода.

Для отображения нужны частные `views/cameras.json`, `views/rays/*.npz`,
`views/photos/*.png`. SHA камер намеренно закреплён в скриптах. Систему
координат, изображения, калибровку и эти лучи нельзя заменять независимо.
Пути передаются явно через CLI; значения по умолчанию относятся к рабочей
станции этого опыта. Все выходные каталоги должны быть новыми.

Linux-экспорт сеток и OpenMVS XYZ использовал Python 3.11, NumPy 2.4.6,
Open3D 0.20.0, Pillow 12.2.0. Локальное сравнение с готовыми кэшами требует
только NumPy и Pillow. `render_mesh.py` и `export_xyz.py` рассчитаны на Linux
и ограничивают виртуальную память собственного процесса. Общий срок,
наблюдение, завершение дерева процессов и бюджет задаёт исполнитель среды.

## Native Meshing

После настройки PATH и библиотек закреплённого runtime, проверки SHA входов
и допуска среды каждый JSON передаётся обычному native CLI:

```bash
export OMP_NUM_THREADS=8 OMP_THREAD_LIMIT=8 OPENBLAS_NUM_THREADS=8 OPENCV_FOR_THREADS_NUM=1
ulimit -v 20971520
mkdir -p /root/photo-cad/fusion/1M
timeout --signal=TERM --kill-after=20s 2250s python3 -c 'import json,subprocess,sys; subprocess.run(json.load(open(sys.argv[1])),check=True)' meshing-1M.json
# После полного завершения первой ветки аналогично meshing-5M.json.
```

Это параметры вычисления, не контроллер аренды. В выполненном опыте каждый
native вызов имел предел 2250 секунд, а пара — общий предел 4440 секунд
с отдельным резервом выгрузки и удаления ресурса. Повторение требует своего
допуска ресурсов и действующего владельца процессов.

В каждой ветке сохраняются `densePointCloud_raw.abc`, `mesh.obj`,
`densePointCloud.usda` и связанный `densePointCloud_landmarks.usdc`.
Истинное premesh cloud экспортируется из **raw ABC**, а не из финального USDA:

```bash
timeout --signal=TERM --kill-after=10s 180s aliceVision_convertSfMFormat --input "$ARM/densePointCloud_raw.abc" \
  --output "$ARM/raw-fused-native.ply" --describerTypes unknown \
  --views false --intrinsics false --extrinsics false --structure true \
  --observations false --surveys false --maxCoresAvailable 8
```

## Сравнение 1M / 5M

На допущенной Linux-машине для каждой сетки отдельно строится кэш шести видов.
`VIEWS` содержит исходные камеры и лучи; `MESH_SHA` — SHA именно этого OBJ.

```bash
python3 render_mesh.py --mesh "$ARM/mesh.obj" --expected-sha256 "$MESH_SHA" \
  --views-source "$VIEWS" --out "$CACHE" --memory-gib 12
```

Для native OpenMVS PLY/OBJ, уже записанного в общем SfM frame, этот же
renderer вызывается с `--mesh-frame sfm`: дополнительное отражение осей не
применяется. По умолчанию сохранён `av-obj` и прежнее `diag(1,-1,-1)`.
Формат файла сам по себе не определяет систему координат. Конкретный frame,
SHA mesh и source rays записываются в `run.json`. Контроль этой возможности —
в [следующем GOAL](../../docs/reports/2026-11-29/room-quality-program.md).

В опыте оба вызова шли последовательно после Meshing, в общем пределе
600 секунд. Кэш сохраняет собственные SHA, SHA сетки и лучей, версии и ресурсы.
После его сохранения сравнение выполняется локально без Open3D и нового raycast:

```bash
python compare_fusion.py --baseline "$ARM_1M" --candidate "$ARM_5M" \
  --views-source "$VIEWS" --baseline-mesh-cache "$CACHE_1M" \
  --candidate-mesh-cache "$CACHE_5M" --out "$COMPARISON"
```

Получаются шесть панелей фото/cloud/mesh, четыре сечения и `comparison.json`.
Для другой пары того же native формата задаются `--baseline-label "control 3/4"`
и `--candidate-label "candidate 2/3"`: подписи и поле `labels` отражают опыт.
Внутренние ключи и имена файлов `1M`/`5M` сохранены для прежних потребителей;
их соответствие явно записано в `comparison.json`.
Raw PLY остаётся в SfM axes; только native OBJ отображается через
`diag(1,-1,-1)`. Точки не обрезаются по сетке, не сглаживаются и не подгоняются.
Занятость пикселей и mesh hits не являются площадью правильной поверхности.
Сечения — угловые полосы камеры, а не срезы постоянной физической толщины.

## Проверка нового OpenMVS cloud

Использован [официальный Ubuntu x64 ZIP v2.4.0](https://github.com/cdcseacave/openMVS/releases/download/v2.4.0/OpenMVS_Ubuntu_x64.zip),
SHA256 `7104ae1ddd6ca38fbca9e0e4a70b20af59e21e0b497eb7181c864fbf38ca8d00`.
`BIN` указывает на распакованные executables. В выполненной Ubuntu-среде
потребовалась штатная runtime-библиотека `libgomp1`; `ldd` и native help
проверены до запуска. Окружение Meshroom (`PYTHONPATH`, `LD_LIBRARY_PATH`)
не переносится в OpenMVS и отдельное окружение анализа.

В `/root/photo-cad/openmvs-workspace` размещаются только проверенные `images`
и `sparse`: 77 undistorted PINHOLE кадров и настоящие sparse tracks.
Исходный distorted FULL_OPENCV workspace и старые `stereo/depth_maps`
не подставляются. Фактическая команда импорта:

```bash
cd /root/photo-cad
unset PYTHONPATH LD_LIBRARY_PATH
export OMP_NUM_THREADS=4 OMP_THREAD_LIMIT=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
ulimit -v 20971520
mkdir -p openmvs-readiness/import
timeout --signal=TERM --kill-after=10s 120s "$BIN/InterfaceCOLMAP" \
  -i /root/photo-cad/openmvs-workspace \
  -o /root/photo-cad/openmvs-readiness/import/scene.mvs \
  --image-folder /root/photo-cad/openmvs-workspace/images --max-threads 4
```

В опыте импорт сообщил 77 изображений и 30012 sparse points. SHA scene —
`ba1aee65fabc970eed4859fe1cfd1cba1df306236a316259878769ebc0fd356c`;
все 77 extrinsics совпали с текущим AV SfM в пределах 2.22e-15.
Это проверка переноса, а не независимой точности камер.

Точный argv сохранён в [densify-openmvs.json](densify-openmvs.json).
Native DensifyPointCloud использует проверенный InterfaceCOLMAP workspace и
отдельный новый рабочий каталог без старых depth maps. Точная версия,
команда, фактическое разрешение, исходы и ограничения приведены в отчёте.
Нормализация, обрезка ROI и добавление tower points выключены. Native PLY
с pointViews сохраняется неизменным вместе со сценой и картами глубины.

В выполненном запуске рабочий каталог — `/root/photo-cad/openmvs-densify/run`.
Сохранённые в scene относительные пути всех 77 кадров проверены именно из
этого каталога. Native timeout — 2370 секунд, общий владелец процесса — 2400;
OMP 8, OpenBLAS/MKL 1, виртуальная память 20 GiB. До нового запуска проверяются
отсутствие старых `.dmap`/конфигураций, хэши входов, свободный диск и свой срок
аренды. Повторное использование промежуточных depth maps меняет этот опыт.

Из нового рабочего каталога JSON исполняется тем же обычным вызовом Python
`subprocess.run(json.load(...), check=True)`, как в разделе Meshing, с native
timeout 2370 секунд. Перед этим OMP/OMP_THREAD_LIMIT меняются на 8,
OpenBLAS/MKL остаются 1. Относительные пути изображений в scene привязаны
к глубине рабочего каталога; их проверка обязательна при переносе.

Штатный Open3D reader создаёт только аналитическую копию XYZ. Скрипт проверяет
число вершин по native PLY header и точное равенство координат при перечитывании
XYZ в порядке reader; собственный parser pointViews не создаётся.

```bash
python3 export_xyz.py --native "$NATIVE_DENSE_PLY" \
  --expected-sha256 "$NATIVE_SHA" --out "$XYZ_EXPORT" --memory-gib 12
python compare_clouds.py --baseline "$ARM_5M/raw-fused-native.ply" \
  --candidate "$XYZ_EXPORT/dense-ordered.xyz" --candidate-native "$NATIVE_DENSE_PLY" \
  --candidate-identity "$XYZ_EXPORT/xyz-identity.json" \
  --views-source "$VIEWS" --out "$CLOUD_COMPARISON"
```

Этот последний анализ сравнивает только два настоящих облака. Старые AV mesh
не подставляются в качестве результата OpenMVS. Exit code, число точек или
плотная проекция сами по себе не заменяют осмотр всех областей по фотографиям.
