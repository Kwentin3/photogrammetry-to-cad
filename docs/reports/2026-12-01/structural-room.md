# Goal #54: multiview → структурные поверхности комнаты

Пользователь получает реальные 3D-поверхности PlanarSplatting для комнаты B и
переноса на Dice A16, полный native mesh, интерактивное сравнение с наблюдениями,
три статичных вида и контрольные фотопроекции. Для B сохранён редактируемый
STEP из29 отдельных открытых прямоугольных faces. Это не оболочка комнаты:
контуры окна/двери и связи деталей метод здесь не восстановил как CAD-топологию.
Для A технический прогон успешен, но объектная геометрия плохо согласована
с исходным облаком; подходящих примитивов для заранее заданного CAD-отбора нет.
STEP A не изготовлен из предположенного куба.

Оба прогона **5000iterations + native merge завершены**. B cached optimization
и merge заняли148с (12:46:08–12:48:36Z), до этого реальные priors получены за21с.
A fresh priors/optimization/merge заняли148с (12:50:03–12:52:31Z).
Raw iteration5000 содержит2024 прямоугольника B и333 A. Final native outputs —
триангулированные mesh B241484vertices/379820triangles и A37660/64733;
ни99 merged groups B, ни2024 primitives не являются числом физических деталей.
Владелец разрешил root один общий GPU до4ч/$2 для четырёх направлений;
operations владеет последовательными leases, выгрузкой и удалением ноды.

## Выбранный native маршрут

Выбран официальный [ant-research/PlanarSplatting](https://github.com/ant-research/PlanarSplatting/tree/ec626fd1a87600c6253df6099675e71e96b3a026),
commit `ec626fd1a87600c6253df6099675e71e96b3a026`. Репозиторий
`IceTTTb/PlanarSplatting` содержит сайт, а ссылка Code на сайте ведёт к
`ant-research`. Переносить адрес сайта как inference implementation нельзя.

Используется предусмотренный авторами
[`run_demo_colmap.py`](https://github.com/ant-research/PlanarSplatting/blob/ec626fd1a87600c6253df6099675e71e96b3a026/run_demo_colmap.py).
Он читает существующие COLMAP камеры, sparse tracks и фотографии; получает
depth и normals от Metric3Dv2 ViT-L; штатно приводит inverse depth к sparse
depth каждой камеры через scale/offset. Затем native TSDF fusion и pre-align
согласуют priors, оптимизируются 3D-плоскости, штатный merge выдаёт planar PLY.
Этот вход **не вызывает VGGT и не переоценивает позы**. `run_demo.py` с VGGT
позами здесь не заменяет фиксированный baseline.

Разделение вклада:

| Этап | Что делает | Источник геометрии |
|---|---|---|
| Learned prior | Metric3Dv2 ViT-L: depth + normals каждого train изображения | Обученная monocular гипотеза; не обмер и не независимый эталон |
| Native gauge alignment | Scale/offset inverse depth по sparse tracks, затем per-view depth pre-align к fused mesh | Прежние AV/COLMAP sparse и согласование learned priors; камеры остаются фиксированными |
| Per-scene optimization | 5000 итераций положения, нормали и радиусов planar primitives | Multiview consistency depth/normal observations, а не обучение новой pretrained модели |
| Native geometric postprocess | TSDF, объединение coplanar fragments, перенос mesh vertices на плоскости, planar PLY | Математическая аппроксимация; не гарантированная finite topology |

Depth и normals являются supervision: удачная оптимизация будет показывать
согласование с этим prior, поэтому нужны сравнение с AV5M и контрольные
проекции на исключённые фотографии. Из source не следует, что отверстие окна
или конечный контур двери обязаны сохраниться после TSDF/merge.

Фактические regularizers source: итоговый optimization loss равен
`exp(-iteration/5000) * [2*depth_L1 + 2*(normal_L1 + normal_cos)]`.
Depth loss тренировки ограничен depth≤10, visibility pass использует default≤4.
Межплоскостных90°/Manhattan/orthogonality losses в выбранном пути нет.
`regularize_plane_shape` пересчитывает центр и симметричные полуразмеры того же
прямоугольного primitive; это не приведение разных стен к прямым углам.
У каждой primitive локальные оси ортонормированы и граница прямоугольная;
это параметризация, не измеренная форма проёма. Начальные радиусы0.05,
native demo clamp0.001–0.5 scene units; small primitives затем prune0.02.
Merge существенно меняет геометрию: объединяет normals в группах25°coarse/15°fine,
заменяет их median normal группы, переносит точки на соответствующие плоскости
и объединяет connected/coplanar части с distance thresholds0.1/0.05.
Это явная coplanarity аппроксимация; полученные углы не называются измеренными.
Native floor/ceiling heuristics отключены до predictions. Thresholds после
контрольных проекций не перенастраиваются.

## Фактический CPU preflight

Набор B: прежние77 JPEG4160×3120, fixed AV/COLMAP sparse, физический масштаб
неизвестен. В inference включены только прежние train lists:

| Вход | Train views | Controls, исключены из priors/оптимизации | Sparse points |
|---|---|---|---:|
| `first` | 093741, 093743, 093745, 093748, 093750, 093752, 093754, 093802 | 093759, 093803, 093805 | 2150 |
| `second` | 093727, 093730, 093901, 093902, 093904, 093909, 093913 | 093906, 093907, 093911 | 2487 |

Полные имена: `IMG_20261126_<suffix>.jpg`. Это views из frozen
[`benchmark.json`](../../../examples/learned-room/benchmark.json), а не
выбор по новым предсказаниям. Controls ранее участвовали в SfM/dense; независимость
ограничена новым inference/fit, как в #52.

Прямой native demo нельзя кормить исходным `FULL_OPENCV` text model: demo читает
binary и только первые4 intrinsic parameters, не исправляя дисторсию. Тонкий
[`structural_room_prepare.py`](../../../scripts/structural_room_prepare.py)
вызывает существующего владельца slicing `photo_lines.py --prepare-only`, затем
`pycolmap.undistort_images`4.2.0 с `max_image_size=1040`, `num_threads=1`.
Новых SfM/triangulation/dense/projection/fit здесь нет.

Фактически оба входа получены: одна `PINHOLE` камера1040×771,
`fx=399.1597000937207`, `fy=399.1679487989886`,
`cx=519.6400000000001`, `cy=383.49589423076924`.
Максимальное изменение pose matrix относительно source равно **0.0** для
каждого кадра. RGB и K преобразованы одним native undistorter. Frame, scale,
углы и форма не изменены. Sparse depth support267–1354 на view первого узла
и348–1730 второго: native requirement `>10` соблюдён до priors inference.
P10–P90 положительной sparse Z по views лежат приблизительно в диапазонах
0.64–2.45 и1.04–4.60 scene units. Native TSDF truncation5scene units может
обрезать более дальние части, это нужно сохранить в limitations, а не
переопределять после просмотра контрольных результатов.

Private receipts, source hashes и входы:
`WORK/structural-room/prepared/{first,second}/receipt.json`,
`WORK/structural-room/prepared/{first,second}/colmap/{images,sparse}`.
Полный receipt: `WORK/structural-room/prepared/receipt.json`.
Размеры готовых COLMAP пакетов3,529,392 и3,039,592B, всего6,568,984B.
Исходные фото и sparse не включаются в Git.

## Версии, права и готовый GPU пакет

Подтверждённые pins:

| Компонент | Pin |
|---|---|
| PlanarSplatting | `ec626fd1a87600c6253df6099675e71e96b3a026` |
| Metric3D submodule | `20f5c8af12f18196eea5ac53c0f40ffe853b1463` |
| diff-rect-rasterization | `78ef49aebdfa437d19e328cf700353f23db74f74` |
| GLM для обеих extensions | `2d4c4b4dd31fde06cfffad7915c2b3006402322f` |
| PyTorch3D V0.7.8 | `75ebeeaea0908c5527e7b1e305fbc7681382db47` |
| Runtime geometry | Open3D0.18.0 official cp310/manylinux2_27 wheel; actual trainer/import+full B run PASS |
| Headless runtime pins | pyglet1.5.27, addict2.4.0, typing_extensions4.16.0 |
| Metric3D HF repository | `JUGGHM/Metric3D`, revision `80d2d1410afb4b23cd9d18c6be9144483d4b70b6` |
| Prior file | `metric_depth_vit_large_800k.pth`, 1,647,972,663B |
| Prior SHA256 / HF LFS oid | `15328ffc42b528b95f188687418f6f03b3f123eb34ccdbd686c112abbea6d972` |

Checkpoint доступен по HTTP без token/gated approval. Файл скачан на provider
штатным downloader, SHA256 проверен; operations сохранил его локально вместе
с полным native backup. Actual Metric3D загрузил эти веса и получил priors A/B.
Native Windows HF0.36.0/Xet1.8.0 с concurrency4 не дал начального прогресса;
RunId `6767dad7a6794f0697736dd2daa25503` адресно остановлен,
`exit130 reason=cancelled cleanup=confirmed`. Resume cache сохранён, новый
одновременный downloader не запускался. GPU пакет использует штатный aria2
на provider и тот же pinned URL/SHA, без отключения TLS.
Xet ETag отличается от LFS SHA256: для проверки брать именно SHA256 выше.
Точное имя требуется для штатного `torch.hub` cache; заранее положить проверенный
файл в `$TORCH_HOME/hub/checkpoints/metric_depth_vit_large_800k.pth`.

Основной PlanarSplatting LICENSE — Apache2.0, Metric3D code — BSD2-Clause.
Rasterizer и quaternion CUDA extension содержат Graphdeco research/evaluation
terms. Это допускает текущий исследовательский опыт, но весь стек нельзя
объявлять свободным для коммерческого продукта по Apache корня. HF repository
не предоставляет отдельной model card/license для весов; файл опубликован
авторами и вызывается официальным source, но права на дальнейшее распространение
весов отдельно не подтверждены. Веса не публикуются в Git.

Минимальная source-native среда: Python3.10, Torch2.3.1, torchvision0.18.1,
torchaudio2.3.1, cu121, xformers0.0.27 и requirements автора. PyTorch3D V0.7.8
[официально поддерживает Torch2.3.1](https://github.com/facebookresearch/pytorch3d/blob/75ebeeaea0908c5527e7b1e305fbc7681382db47/INSTALL.md).
Найден и скачан готовый официальный conda package
[`pytorch3d-0.7.8-py310_cu121_pyt231.tar.bz2`](https://anaconda.org/pytorch3d/pytorch3d/files),
28,744,468B. Publisher MD5 `f26d84e0d0c180671c4aa4dc86d1cfa6` совпал;
локальный SHA256
`24badc432510a4717ba9ca08032f225d0df30e29ac2dc429065a954264a3d0aa`.
Package metadata требует Python3.10/Torch2.3.1/pytorch-cuda12.1.
Это устранило основной PyTorch3D source build; actual GPU import и module paths
в отдельном env-base проверены. Нужны nvcc12.1, gcc/g++, ninja для двух extensions,
EGL/OpenGL runtime для native depth pre-align. Не устанавливать целиком старый
Metric3D requirements_v2 с Torch2.0.1: нужный backbone уже вызывается owner-ом
PlanarSplatting, чей requirements — исходная точка.

Проверен официальный registry manifest
`pytorch/pytorch:2.3.1-cuda12.1-cudnn8-devel`:
`sha256:a22a1fca37f8361c8a1e859cd6eb6bd9d1fb384f9c0dcb2cfc691a178eb03d17`,
Linux/amd64, CUDA12.1.1/cuDNN8.9, compressed layers9,127,208,170B.
Его выбирают как provider instance image, а не запускают nested Docker.
Manifest/config сохранены в `WORK/structural-room/pytorch-image-{manifest,config}.json`.
Actual image подтвердил Python3.10.14, Torch2.3.1cu121, nvcc12.1; обе CUDA
extensions собраны и импортированы в env-base. NVIDIA EGL1.5 и настоящий
pyrender triangle32×32 прошли до inference. Для другого image требуется новая
проверка затронутой среды; `torch.version.cuda` сам по себе не доказывает nvcc.
Общая среда других направлений не изменялась.

Оценка пакета для root, **не измеренные runtime цифры**:24GiB VRAM,
32GiB host RAM,4CPUthreads для build, минимум30GiB свободного диска сверху
image/окружений других направлений. С prebuilt setup/extensions15–30мин;
priors+5000iterations+merge первого8view узла до15мин; выгрузка/резерв10мин.
Primary пакет — до55мин. Второй7view узел и object transfer A — дополнительные
ограниченные15мин каждый, только при оставшемся общем лимите. При solver/build
проблеме PyTorch3D source fallback добавляет до30мин и выполняется в общем
согласованном пределе, не образует новую аренду. Для RTX3090 build ограничивать
`MAX_JOBS=2`, `TORCH_CUDA_ARCH_LIST=8.6`, OMP/BLAS≤4; до запуска наблюдать RAM,
GPU memory, log freshness и известный PID/process group. При конфликтующем
незавершённом расчёте не запускать повтор. Стоимость аренды root рассчитывает
однократно для общего пакета четырёх направлений; этот отчёт её не разрешает.

Измеренные значения отделены от этой оценки: B во время optimization наблюдался
с RSS≈1.95GiB и VRAM≈972MiB; это отдельный sample, не установленный peak или
минимальное требование. Сборка с MAX_JOBS2 наблюдалась с RSS≈1.6GiB. На общей
RTX3090 cold setup с packaging failures и диагностикой занял примерно42мин
(12:03–12:45Z), а сами успешные нативные расчёты — минуты. Исправленный рецепт
сохраняет реальные версии, а не обещание15мин установки на любой image.
Optional second B подготовлен, но не запускался.

## Точные штатные команды

Подготовка Windows запускается через обязательный managed executor, в старом
photo environment с pycolmap4.2.0:

```text
python scripts/structural_room_prepare.py --locations <private input-locations.json> --output <private WORK>/structural-room/prepared
```

На GPU source checkout разворачивается по pin. Общий base других направлений
не обновляется. Канонический исправленный рецепт использует отдельный
`env-base`, созданный native `conda create --clone /opt/conda --copy` из exact
provider image, где Torch/CUDA/EGL уже проверены. Это сохраняет coherent
MKL/zlib/libffi stack вместо повторного SAT solve старых версий. Exact local
PyTorch3D package устанавливает conda file-install; авторские requirements
доставляет pip. Actual import/extension проверки обязательны именно в новом
артефакте, а не в соседнем base prefix.

Готовые узкие рецепты для root:
[`structural_room_setup.sh`](../../../scripts/structural_room_setup.sh) и
[`structural_room_run.sh`](../../../scripts/structural_room_run.sh).
Они вызывают штатные apt/conda/pip/aria2 и native demo, не управляют арендой,
не создают сервер и не заменяют владельца remote deadline/process group.
Downloaded local conda package используется без PyTorch3D compilation.
Source snapshot archive13,839,353B:
`acf50aa895428ece3631f921de13ff7626a01e2b6ebcf0e3cd270e2ac050b0f8`.
`room.conf`1605B SHA256
`8809ec93b1d1bc9563b398010b4e16f0d0399834dfadc1c8cdee56cc022e7134`.
Ниже эквивалентный native рецепт; actual environment сохраняется после setup.

```bash
nvcc --version
g++ --version
export MAX_JOBS=2 TORCH_CUDA_ARCH_LIST=8.6 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
conda create -y -p /workspace/goal54/structural-room/env-base --clone /opt/conda --copy
conda activate /workspace/goal54/structural-room/env-base
conda install -y -p /workspace/goal54/structural-room/env-base /workspace/goal54/structural-room/pytorch3d-0.7.8-py310_cu121_pyt231.tar.bz2
git clone https://github.com/ant-research/PlanarSplatting.git
cd PlanarSplatting
git checkout ec626fd1a87600c6253df6099675e71e96b3a026
git submodule update --init --recursive submodules/Metric3D submodules/diff-rect-rasterization submodules/quaternion-utils/third_party/glm
python -m pip install -r requirements.txt typing_extensions==4.16.0 pyrender==0.1.45 pyglet==1.5.27 addict==2.4.0 open3d==0.18.0
python -m pip install ninja
python -m pip install --no-build-isolation submodules/diff-rect-rasterization submodules/quaternion-utils
python -m pip check
python -c 'import torch,diff_rect_rasterization,quaternion_utils; from pytorch3d.ops import knn_points; print(torch.__version__,torch.version.cuda,torch.cuda.is_available())'
python -m pip freeze > environment-actual.txt
```

Native `utils_demo/demo.conf` копируется в отдельный `room.conf`; меняются
только `merge_coarse.floor_height=-1`, `merge_coarse.ceiling_height=-1`,
`merge_fine.floor_height=-1`, `merge_fine.ceiling_height=-1`. Source merge
использует `[0,0,1]` как floor normal; у AV нет подтверждённой вертикали,
поэтому эта предусмотренная эвристика отключается до предсказаний. Остальные
thresholds/5000iterations/3000 initial primitives сохраняются. Один и тот же
conf применяется к обоим узлам. `pose.scale=1`, `pose.offset=[0,0,0]`.

Фактическая установка на общей RTX3090 выявила packaging gaps ДО inference.
Conda configured channels не предоставили numpy1.26.1; дублирующий conda pin убран,
exact numpy1.26.1 установил штатный авторский pip requirements wheel.
Следующий import Torch2.3.1 с выбранным solver MKL2025.0.0 упал с
`undefined symbol: iJIT_NotifyEvent`, соответствующий
[известному PyTorch ABI issue123097](https://github.com/pytorch/pytorch/issues/123097).
Попытка same-prefix MKL2024 встретила libmamba segfault139 до действий;
classic solver сообщил PackagesNotFound, официальный Intel endpoint вернул403
при доступном каталоге. Каталог весов/пакета не доказывает доступности самого
artifact. Вместо нового стека operations проверил **реальную принятую base**:
Torch2.3.1/cu121 GPU tensor PASS с MKL2023.1.0 `h213fc3f_46344` и
intel-openmp2023.1.0 `hdb19cb5_46306`, official defaults/cache уже присутствуют.
Попытка classic pin этих working-base builds также достигла native solver
timeout180s без package actions. Проверка metadata показала дальнейшие
зависимости zlib/libffi; force/no-deps closure не применялась.
Первый setup lease закрыт PARTIAL с сохранённым failed prefix. Root разрешил
одну bounded альтернативу до15мин: native clone целиком принятого base stack
в `env-base`, затем те же author requirements/prebuilt/extensions. Alternative
lease начат12:23:33Z, hard deadline12:38:33Z; clock не перезапускается из-за
отдельных команд. Это исправление наблюдаемого runtime разрыва, не изменение
метода. Torch/CUDA версии,
model source, priors и configuration не изменяются;
LD_PRELOAD/core patch не применяются. Original traces, operator commands и
actual environment freeze сохраняет GPU operations. Native conda activation
выполняется с временным `set +u`, затем возвращается `set -u`.

Native clone завершился за36с. Official local PyTorch3D file-install прошёл без
повторного SAT solve; rasterizer и quaternion CUDA wheels собраны MAX_JOBS2 для
arch8.6. Проверены sys.executable и реальные `_C` module paths: Torch/NumPy/
PyTorch3D/rasterizer/quaternion принадлежат env-base. `quaternion_utils` —
namespace package с `__file__=None`; проверялся именно `quaternion_utils._C`.
CUDA tensor probe прошёл в том же prefix.

Дополнительные адресные runtime fixes: typing_extensions4.16.0 согласовал
транзитивные pydantic/anyio; pyrender0.1.45 требует совместимый pyglet1.5.27,
native Xrender/GLU; bundled Metric3D mmcv_utils импортирует addict2.4.0.
Первый настоящий B inference получил data.pth за21с, затем trainer выявил
недостающий libusb-1.0-0 и несовместимость latest Open3D0.20 с GLIBCXX base.
Одна замена на официальный Open3D0.18.0 cp310/manylinux2_27 wheel восстановила
actual Open3D + trainer + SceneDatasetDemo imports. Wheel SHA256:
`f649d5d58090f73a337895fb0022c7b05c00f47f704b5722b103cceba04cc870`.
После этого B продолжен штатным `--use_precomputed_data`; saved priors hash
не изменился, inference/EGL не повторялись. A затем прошёл fresh path целиком.
Original setup lease PARTIAL и15мин base-clone alternative сохранены отдельно;
последующие подтверждённые runtime dependency fixes и actual jobs отражены
operations как отдельные стадии. Core/model/config математически не менялись.

```bash
export TORCH_HOME=/workspace/goal54/structural-room/weights
export PYOPENGL_PLATFORM=egl
python run_demo_colmap.py -d /workspace/goal54/structural-room/prepared/first/colmap -o /workspace/goal54/structural-room/results/first --conf_path /workspace/goal54/structural-room/room.conf
# Optional second node, only inside remaining authorised time:
python run_demo_colmap.py -d /workspace/goal54/structural-room/prepared/second/colmap -o /workspace/goal54/structural-room/results/second --conf_path /workspace/goal54/structural-room/room.conf
```

Timeout/process group/resource limits задаёт владелец общего remote run.
Не использовать `--use_precomputed_data` для первого запуска; после сбоя
повтор разрешён только при проверенной идентичности saved `data.pth` и source.
Сохранить `data.pth` (priors/камеры), native `mono_mesh.ply` в корне input
COLMAP package, checkpoints, logs/config, исходные planar primitives до merge,
final `*_planar_mesh.ply`, environment и hashes. Не ограничиваться рендером.

## Приёмка actual3D и CAD

После расчёта осмотрены native primitives и merged mesh с нескольких ракурсов,
созданы пространственное сравнение и контрольные фотопроекции. TSDF mesh имеет
свой уровень дискретизации; он не эквивалентен finite CAD faces. Оценка AV5M
использует те же локальные области без ICP/local refit по эталону. У B identity
scene transform; у A только записанный inverse unit Sim3.

Контрольные проекции используют существующего владельца камеры #51/#52
с правильной исходной дисторсией. Двусторонние spatial residuals/coverage
сохранены отдельно от качественных edge overlays. Надёжные semantic boundaries
и adjacency этим запуском не получены: недостающие операции — finite trimming
и связывание границ. STEP-export триангуляции не подменяет восстановленную
редактируемую модель комнаты. Thickness, hidden faces,90° или metric dimensions
не добавлялись.

Выдача raw primitives в CAD ограничена заранее согласованным cap32 для стоимости
representation, а не отбора лучшей геометрии. Adapter
[`structural_room_to_cad.py`](../../../scripts/structural_room_to_cad.py)
проверяет точный авторский формат4vertices/2triangles на primitive. Он оставляет
целые исходные rectangles с центром в frozen common ROI/rawbbox, упорядочивает
по их native площади и фиксирует IDs **до holdout**. Coordinates не меняются,
не добавляются holes, adjacency или скрытые surfaces. Existing `build_open_patch`
сам проверяет planarity, native CAD validity и STEP round-trip. Degenerate или
непланарные quads явно отклоняются, не исправляются ради STEP. Counts, retained
area и доли записываются; сумма площадей включает overlaps и не является unique
coverage. Full merged output оценивается отдельно от этого ограниченного CAD.

CPU команды после выгрузки реальных outputs, от корня source:

```text
python scripts/assess_surface_observations.py --surface <B-full-native-merged.ply> --data-dir <WORK>/inputs/B --benchmark examples/spatial-reconstruction/benchmark.json --regional --scene <frozen-B-scene.json> --support-radius 0.012 --out <fresh-B-assessment.json>
python scripts/structural_room_to_cad.py --native-rectangles <B-native-5000-colorPrim.ply> --data-dir <WORK>/inputs/B --benchmark examples/spatial-reconstruction/benchmark.json --scene <frozen-B-scene.json> --out <fresh-B-parameters.json>
python scripts/build_open_patch.py <fresh-B-parameters.json> <fresh-B-CAD-directory>
python scripts/step_to_inspection_mesh.py --step <B-CAD-directory>/model.step --out <fresh-B-CAD-inspection.stl> --tolerance 0.0001
python scripts/preview_surface_observations.py --surface <B-full-native-merged.ply> --observed <WORK>/inputs/B/raw-crop.ply --out <fresh-B-full-interactive.html>
python scripts/structural_room_views.py --surface <B-full-native-merged.ply> --data-dir <WORK>/inputs/B --scope region --out-dir <fresh-B-three-view-directory>
```

A actual raw/merged outputs сначала переводятся записанным inverse через
`structural_room_frame.py --direction normalized_to_scene --receipt <A16-r3>/receipt.json`.
Прежний unit transform не подбирается заново. Existing evaluator использует
`--regional --support-radius 0.001857064` для object bbox; scene/ROI camera
для A не требуются. Support radiusA=1%frozenrawextent, B=прежний0.012 #50/#52;
это settings наблюдательной согласованности, не производственный допуск.
`structural_room_to_cad.py` для A требует inverse `.frame.json` sidecar и exact
normalization receipt. Глобальная background geometry сохраняется отдельно.

Три статичных PNG создаёт
[`structural_room_views.py`](../../../scripts/structural_room_views.py):
native Matplotlib, azimuth45/135/225°, elevation22°, display sampling seed54,
максимум50000triangles/5000raw points. Region задаёт только framing/display
по frozen bbox; actual geometry не переписывается. Receipt содержит source
hash, full/displayed counts и камеры вида. Отдельный existing interactive HTML
оставляет полный native выход доступным для свободного осмотра.

Для Dice A штатный COLMAP path технически применим: настоящие20 фото,
AV pinhole4272×2848/radialk3, камеры и sparse сохранены в Goal4. Контрольные
04/09/14/19 исключаются из16view priors/optimization, но участвовали upstream
фотограмметрии. Existing native AV ExportColmap #46 найден и использован
локально из прежнего Windows runtime; SHA exporter
`b9e36db56aa5b5603457e7b7ed17a539561e8b269254290a54b811fab3d48e6a`.
[`structural_room_prepare_A.py`](../../../scripts/structural_room_prepare_A.py)
не конвертирует projection: он меняет только photo paths в копии AV scene,
вызывает native exporter, существующий `repair_colmap_tracks.py`, native
`pycolmap.Reconstruction.transform(Sim3d)`, прежний slicing и undistorter.
Native export14741points/45260tracks; repair изменил45257POINT2D_IDX,
camera/images bytes остались исходными. Camera-center discrepancy5.55e-16.
Все45260 исходных observation XY совпали с export точно (max0px); native
reprojection residual median0.316/p951.382px. Все20copied JPEG сохранили hash,
decoded4272×2848 и EXIF orientation1. Никаких rotate/exif-transpose не применено.

Root до predictions задал max frozen raw bbox extent0.1857064→2units,
center `[0.1535439,-0.05753335,0.0314248]`, rotation identity.
Scale10.769688066754835 применён native Sim3 одновременно к cameras/points;
camera/point error≤1.25e-14, slice/undistort pose delta0.0. Получены16train,
11451sparse points, nativePINHOLE1040×348; decoded pixels соответствуют K,
EXIF1. Во время осмотра native undistorted01 виден warped/black rim по периферии;
центральный Dice остаётся видимым. Это наблюдаемое ограничение исходной camera
модели/native undistortion; причина отдельно не переоценивается новым SfM.
Raw/normalized native models и receipts: `WORK/structural-room/prepared/A16-r2/`.

Выявлен конкретный depth-unit blocker ДО priors: при выбранном Sim3 sparse Z
всех кадров≈10.5–11.6units, а `SceneDatasetDemo` вызывает TSDF с hardcoded
`depth_trunc=5`; config параметра здесь нет. Нельзя называть этот вход готовым
к полезному reconstruction без решения о единицах или явного failed attempt.
Root разрешил ДО A priors заменить representation единственным Sim3→0.5units,
с тем же center/no-rotation и сохранением inverse. Решение и исходный bbox
записаны в
[`planarsplat-A-frame.json`](../../../examples/spatial-reconstruction/planarsplat-A-frame.json).
Исходные shared cloud A и benchmark не меняются; `A16-r3` строится от исходного
native export, а не повторной нормализацией `A16-r2`. Старый r2 receipt и
`NOT-RUN.json` сохраняются. Native начальная voxel0.1 покрывает теперь всего
пять voxels по max extent объекта; это заранее известная цена совместимости,
не параметр, подбираемый по результату. Core и frozen room configuration
не патчатся.

`A16-r3` фактически готов: scale2.6924220166887087, inverse scale0.3714128;
scene→normalized translation `[-0.41340497688824945,0.1549040582338573,-0.08460882339003935]`.
Native Sim3 point error0, camera error3.11e-15, дальнейший pose delta0.
Во всех16views sparse depth P10/P90≈2.63–2.90, ниже native5unit cutoff.
Полные пиксельные/pose receipts сохранены. Отдельная копия raw cloud47037points
переведена тем же Sim3 через Open3D, round-trip2.78e-17; она служит companion
frame artifact и не подаётся в PlanarSplatting вместо наблюдений.
[`structural_room_frame.py`](../../../scripts/structural_room_frame.py)
применяет только записанную матрицу или inverse, без fit/crop/topology repair.
GPU input archive `planarsplat-A16-r3.tar.gz`3,632,917B,
SHA256 `7486fefb70bba105ee21ee8678905f00b380df22a607038abb9215874613a95b`;
содержит16image COLMAP package и receipts. A priors/optimization/merge выполнены
полностью с тем же frozen room.conf; последующей подгонки к объектному облаку нет.

Первый native Windows export остановился на Unicode filesystem path после
успешной загрузки20views. Для повторного успешного экспорта использованы два
принадлежащих задаче ASCII junction aliases, без копирования/converting камер.
Failed log сохранён; aliases зарегистрированы в
`WORK/structural-room/ascii-aliases.json`. Обе принадлежащие задаче junction entries
удалены после проверки точных targets, без recursive traversal; original
Dice/WORK targets сохранены. Evidence: `ascii-aliases-cleanup.json`.

Native full-field output A сохраняется целиком. Белый фон виден на исходных
фотографиях; его возможные плоскости не считаются ложными только потому, что
object-cloud их не содержит. Объектная spatial оценка ограничивается frozen raw
A bbox, outside fraction и ручной отбор показываются отдельно. Аналогично для B
используется общая frozen ROI через existing regional evaluator; поверхности
вне неё называются **unassessed**, полный mesh не подрезается и не исправляется.

## Фактический spatial результат, CAD и осмотр

Выдача находится в постоянной ASCII-папке
`D:/Share/Spatial-reconstruction-20261201/structural-room`.
Папки `A` и `B` содержат native raw/final PLY, assessment JSON, standalone
`comparison.html`, `views-final/view-01.png`–`view-03.png`, контрольные
`control-photos/*.png` и receipts. HTML включает полный mesh и raw observations,
работает без CDN; PNG ограничивают только отображение и framing. У B показаны
50000 из379820triangles, поэтому кажущиеся мелкие пропуски могут возникать от
display sampling. Визуальный диагноз отверстия требует полного HTML/mesh.

### Что именно является native final output

| Артефакт | B first8 | A16-r3 |
|---|---:|---:|
| `planarSplat_5000__colorPrim.ply` raw rectangles | 2024 quads =8096v/4048t | 333 quads =1332v/666t |
| Active primitives после заключительного visibility/prune | 2013 | 333 |
| Coarse/fine merged planar instances в train.log | 104/99 | 56/53 |
| `example_planar_mesh.ply` final native triangulated surface | 241484v/379820t | 37660v/64733t |

Source chain: [`trainer.py::run`](https://github.com/ant-research/PlanarSplatting/blob/ec626fd1a87600c6253df6099675e71e96b3a026/planarsplat/run/trainer.py#L70)
вызывает train, затем
[`merger`](https://github.com/ant-research/PlanarSplatting/blob/ec626fd1a87600c6253df6099675e71e96b3a026/planarsplat/run/trainer.py#L169).
Merger получает `get_coarse_mesh` через рендер **оптимизированных** primitives,
TSDF voxel0.02/sdf0.08 и native grouping/projection, затем сохраняет final PLY.
Это не начальный monocular `mono_mesh.ply` с TSDF voxel0.1. Число99 сообщает
[`merge_util.py:203`](https://github.com/ant-research/PlanarSplatting/blob/ec626fd1a87600c6253df6099675e71e96b3a026/planarsplat/utils/merge_util.py#L203)
как count merged planar groups; оно не является числом mesh faces, CAD деталей
или измеренных стен. Raw plot сделан до последних prune, отсюда2024 vs2013 B.
5000 — метка iteration/config; loop содержит5001 update от0 до5000.

Final B SHA256:
`c944cb6ee5241bc186564cb73193b86a00c99fee76dd59614630e3ea31cfafdc`.
Final A normalized SHA256:
`23ebf00a6d55f812a6ae43849008e3b4525d7b109c0c0d7d15db4002a936733c`.
Byte-exact native copies сохранены до преобразований. Для A отдельные
`scene/*.ply` применяют только approved inverse Sim3; round-trip≤4.44e-16,
топология неизменна. Scene final SHA256:
`6549256f5b890ab5b1ded6e31276562efd572ba28916a63183da66255d6871be`.
Оба final mesh orientable/edge-manifold с открытыми границами, не watertight.
Full priors data.pth, checkpoints, mono_mesh, configs, source/env, raw5000 и
final folders сохранены в полном private operations backup, отдельно от компактной
выдачи. Локальное native чтение A/B подтверждено до разрешения удаления GPU.

### Пространственное согласование

Existing `assess_surface_observations.py` сравнивает full final mesh с исходными
наблюдениями без ICP/refit. Reserved observations — прежний пространственный
holdout, а не независимый обмер; все исходные фото участвовали upstream SfM/dense.
Новые priors/optimization не видели исключённые control photos. Support radii
B0.012 и A0.001857064 зафиксированы root до оценки; физические единицы неизвестны.

| Наблюдение | B common ROI/rawbbox | A frozen object rawbbox |
|---|---:|---:|
| Reserved points → full surface: median | 0.0358667 | 0.0672036 |
| Reserved points → full surface: P95 | 0.1506662 | 0.1210204 |
| Reserved points within support radius | 16.14% из21084 | 0.556% из8807 |
| Regional surface samples → all raw points: median | 0.0204596 | 0.0156440 |
| Regional surface samples → all raw points: P95 | 0.0688656 | 0.0488673 |
| Regional samples within radius | 22.90% | 5.59% |
| Area samples внутри scope из100000 | 37305 | 805 |
| Area samples вне scope, unassessed | 62.695% | 99.195% |

Reverse distances используют native area sampling seed54; это не точный
surface maximum. B region — общие frozen photo rectangles + rawcrop bbox,
A — только frozen object bbox. Это не silhouette/occlusion test или GT.
Full-field geometry вне scope сохраняется и не объявляется ложной: у A исходные
фото содержат белый фон, тогда как source cloud ограничен объектом.
Высокая ошибка A внутри object scope и три вида не дают считать восстановленной
форму Dice: P95 point→surface составляет65.17% max raw extent0.1857064.
Причину нельзя строго разделить на learned prior, undistortion и scale-sensitive
TSDF/initial radii по одному запуску. Заранее отмеченные coarse voxels и rim —
ограничения эксперимента, не доказанные единственные причины.

### Открытый CAD и ручная работа

Правило≤32largest-area raw primitives с центром в frozen ROI/bbox зафиксировано
до holdout/control photos, как ограничение representation cost. B:588 из2024
центров внутри scope; из первых32 existing consumer принял29, отклонил3 по
planarity guard1e-7 (deviations1.087e-7,1.151e-7,1.160e-7 scene units).
Coordinates не выправлялись, замены следующими primitives после controls нет.
Сумма площадей29 faces11.52916:7.795% суммы всех raw primitive areas и23.023%
scope primitive areas. Площади включают overlaps; это не процент покрытия стены.
Полные IDs и rejects находятся в `B/parameters.selection.json`, freeze receipts
хранят exact hashes до оценки. Full merged mesh оценён отдельно от CAD subset.

Existing `build_open_patch.py` сохранил `B/CAD/model.py`, `parameters.json` и
`model.step`; native STEP round-trip:29faces,116edges,29wires,29shells,0solids,
0holes,0shared edges. OpenCascade validity и площадь прошли, inspection STL
сделан existing `step_to_inspection_mesh.py`. STEP SHA256:
`3ddd0d64ca3257b5291e93955bc121b03d45d185a743d428595886b10b7316c4`.
Это редактируемые конечные прямоугольные surfaces, а не замкнутые инженерные
детали или готовые window/door contours. Толщина, скрытые стороны,90° и
физический масштаб не назначены. До модели комнаты остаются finite trimming,
семантическое объединение/разделение поверхностей и adjacency; они не выполнены
и их трудоёмкость в часах этим опытом не установлена.

У A ни один из333 raw primitive centers не попал в frozen object bbox, поэтому
тот же заранее разрешённый отбор дал0 CAD faces. Это само по себе не доказывает
отсутствие пересечения mesh с bbox: object-region сравнение содержит805samples.
Неуспех переноса подкрепляют отдельно spatial distances и native views.
CAD threshold или bbox после результата не расширялись; `A/CAD-not-produced.json`
объясняет отсутствие STEP. Full333 primitives и merged field сохранены.

Новых ручных геометрических кликов, normals/planes fit или target-edge
associations в этом направлении —0. Использованы прежние ручные broad ROI B,
frozen source bbox A и root-approved unit representation; это явные manual
inputs, а не learned segmentation или измеренная ground truth.

Контрольные PNG создаёт existing AV camera/project owner с original distortion.
B overlays показывают только29 frozen raw CAD primitive borders; A overlays —
все open boundary edges полного final merged mesh после inverse Sim3.
Это разные качественные диагностические представления, не общий edge score.
Они не учитывают occlusion и не приписывают границам window/door/object labels.
B borders накладываются многими пересекающимися прямоугольниками и не дают
однозначных semantic contours. Из этого subset нельзя заключать, что полный
merged mesh заполняет окно. Для A source/export K округлён native exporter:
проверенные64 train landmark reprojections отличаются от existing full-precision
AV owner максимум≈0.003894px; камеры не менялись ради иллюстрации.
Без заранее сопоставимых targeted edges прежний finite/photo pixel score #50/#52
сюда не переносится; сообщены spatial distances и подписанные control views.
A контрольные04/09/14/19 PNG построены по10371 open boundary edges полного
merged mesh. При осмотре04 видны многочисленные расходящиеся и пересекающиеся
границы через объект/фон; это диагностирует сложность full-field выхода,
а не выделенный контур Dice. Изображения и exact source hashes записаны в receipt.

## Адресно проверенные альтернативы

[AdaptivePS](https://github.com/MCHU-1999/AdaptivePS) — расширение PlanarSplatting
как thesis project. README требует Python3.12/CUDA12.8/Torch2.10,
SAM3/DA3 и дополнительные rasterizer/nvdiffrast builds. Для текущего fixed-pose
эксперимента нет подтверждённого недостатка официального COLMAP path, который
оправдывал бы эту дополнительную среду. Не выдаётся за проверенную альтернативу.

[TopoGS](https://arxiv.org/abs/2607.16838), именно Pan/Chen/Liu/Huang:
Metric3D+SAM initialization, joint geometry/topology optimization и structural
assembly по статье подходят задаче лучше простой planar fusion. Проверены
paper, указанный project URL и author publications: воспроизводимый code/weights
package не найден. Project URL возвращает оболочку сайта без code download.
Это blocker доступности, а не проверка невозможности метода. Одноимённые
нерелевантные репозитории не использованы; текущая практическая альтернатива —
официальный PlanarSplatting, где source/inputs доступны.

[BrepGaussian](https://github.com/yjx2851/BrepGaussian) имеет настоящий
two-stage GS→labeled PCD→plane/cylinder/wireframe pipeline, но source recipe
ожидает NEF-style multiview renders/edges и fine-tuned SAM per-face masks.
Stage1 checkpoint30000 + Stage2 defaults15000 и дополнительный custom CUDA
rasterizer — другой дорогой опыт. Готовый plain-photo→room preprocessing и
права корневого source/ModelScope checkpoint здесь не квалифицированы.
Поэтому он не является запасным нажатием CLI для B; остаётся объектным резервом,
без заявления о готовом STEP и без подмены собственных фото renderer data.

Направление4 доведено до actual A/B 3D, пространственной оценки, контрольных
видов и применимого открытого CAD. Технический путь PASS; геометрическое качество
ограничено на B и неудовлетворительно для object transfer A в этом запуске.
Интеграция общей поставки, независимая приёмка и публикация Goal54 принадлежат
root. Новый GPU расчёт для завершения этого направления не требуется.
