# Каркас из облака: NerVE, Goal #54

Нативный NerVE реально выполнил **облако → конечные пространственные рёбра
и их связность** на frozen Dice A и raw crop комнаты B. Сохранены открываемые
scene-frame OBJ/JSON и исходные PWL. **Пространственный выход получен,
полезный инженерный каркас на этих входах не восстановлен.**
Направление проверено практически; качество геометрии — **PARTIAL / отрицательный
результат для включения в рабочую цепочку A/B**. Это не вывод о всём семействе.

## Фактический результат

Native CUDA inference прошёл четыре авторских ABC demo, затем A/B train-only
с неизменёнными CNN, checkpoints, grid 64³ и normalization. Метод сообщил
7.2287 s, полный root-owned job — 11:25:48–11:26:03 UTC, exit 0,
cleanup confirmed. Распакованный backup сверён по SHA256
`966bd84b3ab731667d3a5761d6fe9e622ae767eb43ecdf99663ede811891338e`.

| Raw PWL | A: Dice | B: комната |
|---|---:|---:|
| Вершины / конечные рёбра | 632 / 335 | 967 / 565 |
| Изолированные вершины | 171 | 354 |
| Открытые endpoints степени 1 | 253 | 246 |
| Компоненты, включая isolated | 298 | 439 |
| Вершин в крупнейшей компоненте | 12 | 137 |
| Ветвления степени >2 | 1 | 125 |

Изолированные вершины и короткие обрывки не удалялись ради показателей.
На A во всех четырёх контрольных фото видны разрозненные штрихи по широким
поверхностям: непрерывные округлые переходы и внешняя форма не стали каркасом.
Точного sharp-edge GT у этого предмета нет; число пропущенных физических рёбер
не придумано. На B граф содержит полосы и сетки фрагментов на стене, около
внутренней рамы, в фоне окна и на границах выбранного участка. Геометрическая
причина каждого ложного фрагмента отдельно не доказана.

Численная поддержка reserved-cloud: медиана / p95 расстояний от 11 samples
каждого native ребра составила A **0.001316 / 0.011932**, B **0.138657 / 0.549627**
scene units. Это поддержка облаком, **не contour accuracy**: штрих внутри
плоской поверхности также может иметь малый residual. Сравнивать эти числа
с метрической точностью или считать полнотой контура нельзя.

B manual association заморожена в 11:36:53 UTC после native 3D и только
training-проекций 748/750/802, до просмотра controls. Принято **0 из 5 имён**:
top/left/right неоднозначны между inner frame/background и outer opening;
bottom не установлен как outer sill; corner смешан с perimeter/surface-grid
фрагментами. Это отсутствие уверенной семантической ассоциации, а не отсутствие
565 native рёбер. Граф не сдвигался, endpoints не менялись, новые соединения
не создавались. Неаннотированная остальная геометрия автоматически ложной
не объявлялась. Native graph SHA256
`f872c7d9b4c174487e6e7624c1fd653677622b0dc7c71940f41842b5d23e1740`.
Fixed controls 759/803/805 после freeze осмотрены без изменения naming.
Root применил неизменённый `assess_analytic_patch.py` к frozen association:
**evaluated 0, missing 14, unevaluable outside FOV 1**. Pooled distance —
**null, не 0 px**: отсутствие ассоциированных target pieces не является
точным предсказанием. Запись naming и причины неоднозначности сохранены.

Native parametric postprocessing создал обе CAD/PWL пары для **всех четырёх
авторских demo**, но не для A/B. B остановился в авторском `get_d2chain`:
после degree-2 chain встретился узел degree <2 (`Degree < 2, not clean`).
Фрагментированность raw B согласуется с этим условием, но сама по себе не
объясняет все причины ошибки. Для A авторский catch сохранил только `38`:
exception type/stack неизвестны, конкретная причина не приписана domain shift.
Готовые parametric curves/CAD по A/B **не получены**. Новый cleaner, closure
или CAD-адаптер для маскировки этого результата не добавлялись.

Проверка выполнена по трём равномасштабным 3D видам, всем frozen фото-controls,
native connectivity и source-frame residuals. Whole-graph проекции включают
непроверенную/возможно закрытую геометрию; отрисовка ограничена sampled pairs
в кадре, occlusion test не применялся. Сильную экстраполяцию radial model вне
обычного поля зрения не выдаём за доказанное физическое ребро или false count.
Полные 3D OBJ/JSON от визуализации не зависят.

Частная выдача относительно `WORK/object-wireframe/`:

- `actual/object-wireframe/output/{diceA,roomB}/raw-scene.{obj,json}` — полный
  исходный graph в scene frame; native PWL лежат в `actual/object-wireframe/NerVE/demo/`.
- `review-A-raw/` — три 3D вида, четыре fixed-control проекции и support statistics.
- `association-B-raw/` — использованные training-проекции; `B-native-association.json`
  — замороженные naming/ambiguities; `assessment-B-named/metrics.json` — существующий evaluator.
- `review-B-viewport/` — контрольные whole-graph проекции после naming freeze;
  `actual/operator/` и `actual/jobs/` — команды, runtime, статусы и ошибки.

Исходные частные фотографии/модели и веса в Git не включаются. Итоговую
постоянную выдачу/backup и закрытие общей аренды собирает root.

## Данные и заранее принятый опыт

Root зафиксировал A до предсказаний: реальные `01.JPG`–`20.JPG` набора
[Dice turntable](https://gitlab.com/photogrammetry-test-sets/dice-turntable-strong-lights-heavily-textured-w-watercolors),
revision `78e0a887ba5263da66910fb4f4da0d9763e9177a`.
Автор — [alansartlog](https://alansartlog.com),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
README на этой версии повторно скачан; лицензию и атрибуцию проверили по нему.
Все двадцать SHA256 фотографий совпали с сохранённым manifest.
Сохранённый manifest объявляет count=33, но его files содержит 20 записей,
и локальный проверенный вход содержит ровно 20 файлов: этот исторический
разрыв явно сохранён, остальные 13 фотографий не приписываются опыту.

Источник реконструкции — сохранённый Goal #4, Meshroom nightly 2026-11-21:
`output/dice/StructureFromMotion_1.json` содержит 20 views, 20 poses и одну
intrinsic; имена всех фото совпали с проверенными оригиналами.
`output/dice/Meshing_1.ply` — 47 037 XYZRGB, без normals, штатный экспорт
densePointCloud через `aliceVision_convertSfMFormat`, не выборка mesh.
SHA256 сцены: `3937ea2de5a7ad337565d53ac38d0ef09d710d33b7b32756940aa916df0f3fc8`;
облака: `7ee3128c7c9bd943c4b412b092c6a11950f53d31593d5d1fa1784c487bab0139`.
Сохранённые native graph/export связывают dense с тем же SfM без промежуточного
scene transform. Подробности прежнего запуска —
[отчёт Goal #4](../2026-11-21/meshroom-2026.md).

Это округлый, неровный реальный предмет. Идеальный куб, прямые углы, симметрия
и скрытые поверхности не заданы. Независимого GT и физического масштаба нет.
Нижние/тыльные ненаблюдаемые границы остаются неизвестными.
NerVE обучен на ABC CAD, его четыре demo также ABC; Dice происходит из отдельной
реальной съёмки. Признаков overlap нет, полная независимость от всех возможных
обучающих источников не доказана.

Общий benchmark готовит root: исходный A и raw AV5M crop комнаты B, выбранный
через broad rectangular ROIs 748/750 без plane inliers или GT labels.
Из фиксированных пространственных ячеек 10³ 20% откладываются seed 54;
моделям передаются train points, оценке — reserved points и originals
04/09/14/19. Все 20 фото ранее участвовали в SfM, поэтому это контрольные
фото для геометрической оценки, а не независимая новая съёмка.
Полному Dice из локального preflight не приписывается статус финального input.

## Выбранный метод и готовые файлы

Выбран [официальный NerVE](https://github.com/uhzoaix/NerVE),
commit `20730c0415ebfb7f87c8124560bf87e29ac91806`, код MIT.
Изучены `demo_predict_pwl.py`, `RawPCDataset`, три модели, `grid_pooling`,
`nerve2pwl`, `PWLCurve` и [статья](https://arxiv.org/abs/2303.16465).
Это отдельная философия: модель предсказывает occupancy, соединения соседних
ячеек и позиции рёбер; авторский graph conversion даёт PWL, затем предусмотрена
необязательная очистка/аппроксимация линиями, окружностями и сплайнами.
Raw PWL сохраняется до этой изменяющей геометрию постобработки.

Архив [demo_data_checkpoint.zip](https://drive.google.com/file/d/1WjzMNgNtoS8Mw7YM1M4hadTABQxLStvt/view)
действительно скачан: **16 200 652 bytes**, SHA256
`aa04f4b0030b06d4682a84ed001c3930c41e5af6dcdc3ca2f283affc9ecfe2b8`.
Получены configs и `model_final.pth` для cube/face/geom:

| Модель | Bytes | SHA256 |
|---|---:|---|
| cube | 5 449 403 | `3a7654ad9c9b9b676cec52a8b944d08e252af30c7566d2402673af36797dffa9` |
| face | 5 648 303 | `9f833d9d22d1a9131bf80533369b49b51d5ecb18233f4fc61181d4b16315ac2d` |
| geom | 5 518 825 | `2dcdfc77b4b8d339a91d21b058ac6e770b403774ed60683eff66a42c716d7e81` |

Отдельных условий лицензии весов в архиве нет: **weights license unknown**.
README прямо предоставляет checkpoints для demo; веса хранятся частно и
не распространяются в Git. MIT кода не выдаётся за отдельную лицензию весов.

Авторский путь использовал Torch 1.12.1+cu113, torchvision 0.13.1+cu113,
nvcc 11.3.122 и сборку штатного CUDA `avg_pooling`.
Собственного CPU inference не добавлено. Старые C++ API не переносятся на
Torch 2 патчем по умолчанию. Для этого опыта нужно отдельное ML-окружение.

## Наблюдаемая локальная проверка

Вызваны неизменённые авторские NumPy/SciPy методы `RawPCDataset.process_input`
(точное AST-извлечение класса, без импорта CUDA и без вызова модели).
Для полного предварительного Dice: 47 037 точек, 11 092 занятые ячейки,
KNN 47 037×8, индексы grid 3…60; подготовка заняла 0.203 s.
Все четыре авторских demo 15 049…49 691 points также прошли.
Локально недоставало только trimesh; 3.23.3 установлен отдельным `--target`
в WORK, существующее окружение не менялось.

Нативная нормализация: bbox center, половина максимального bbox extent,
factor 0.9, grid 64³, KNN=8, cube_shift_mode=None.
Для полного preflight A center `[0.1535439,-0.05753335,0.0314248]`,
half extent `0.0928532`; ошибка обратного преобразования 2.8e-17.
**Финальная нормализация должна считаться по train-only cloud**, эти числа
не переносятся на него автоматически.

После freeze фактически подготовлены и повторно проверены финальные входы:
A **38 230 train points → 9 448 occupied voxels**, B **64 321 → 1 985**.
Train-only SHA256 совпали с root manifests; benchmark SHA256
`c5c88049f5ebcb109390c3b341cc2e5933356f0d3cb9f1de84f5e8caa06e1d0b`.
Дополнительного sampling не было: 50k в авторском training-preparation —
не жёсткое ограничение inference. Отложенные points не вошли в staging.
У B native center `[1.321277,-0.034112,-1.43368]`, half extent `3.07776`;
у train A крайние точки сохранились и transform совпал с preflight.
Точные inverse files лежат рядом с каждым фактическим staged cloud.

Единственный новый адаптер —
[`cloud_wireframe_export.py`](../../../scripts/cloud_wireframe_export.py):
native `{points, edges}` + записанный transform → scene-frame JSON/OBJ.
Владелец предсказания, normalization и graph conversion — NerVE;
адаптер выполняет только точное обратное similarity и сериализацию.
Он не подгоняет, не удаляет, не замыкает рёбра и не назначает topology.
Fixture `native nerve2pwl → adapter` сохранил 2 vertices/1 finite edge,
точные scene coordinates и OBJ indices. Это техническая проверка границы,
не реконструкция реального объекта.

Частные evidence: `WORK/object-wireframe/input-A-candidate.json`,
`weights-manifest.json`, `native-preflight.json`,
`native-preflight-final-train.json`, `final-staging.json`, `export-fixture/`;
публичные документы не заменяют эти фактические файлы.

## Native команды, runtime и сохранение

Окончательные train clouds сохранены в `NerVE/demo` как
`diceA/pc_obj.ply`, `roomB/pc_obj.ply`, список содержит шесть имён:
это обходит native single-name scalar `np.loadtxt`, не меняя ядро.
Четыре ABC demo использованы первыми как smoke. Нативные команды inference
и postprocessing выполнены без изменения:

```bash
python demo_predict_pwl.py
python utils/pwl2CAD/CAD_curve.py
```

`pred_nerve.pkl`, `pred_nerve_pwl_curve.pkl`, авторские CAD demo outputs,
исходный input, версии, transform и ошибки сохранены раздельно.
У A/B сохранён только raw scene export; отсутствие `cleaned-scene` явно.
Препятствие CAD содержательное: неполные и неподтверждённые границы/связность,
а не формат файла. Перенос этого графа в STEP не сделал бы его инженерной
моделью; второго CAD adapter не создавали.

Расчёт — одна RTX 3090 24 GB общего пакета Goal #54, root-owned job, лимиты
6 CPU/MAX_JOBS=2. GNU time: **15.57 s wall, maximum RSS 4 536 400 KiB**
(около 4.33 GiB), без swap; GPU peak VRAM отдельно не измерен.
Setup/компиляция с одной native toolchain альтернативой заняли около 24 min.
Стоимость NerVE отдельно от общего GPU не выделяется: итоговый ledger,
backup и удаление аренды принадлежат root/operations, общий допуск $2/4h/100GB.

На общей базе PyTorch 2.3.1/cu121 создан отдельный native Conda prefix
`/workspace/goal54/nerve-env`: Python 3.8.20, gxx_linux-64 9.5.0,
toolkit 11.3.1 из официальных NVIDIA labels 11.3.0/11.3.1.
Torch 1.84 GB получен штатным aria2 с восемью соединениями, SHA/resume.
Обычный sysroot 2.34/kernel headers 5.14 вызвал наблюдавшуюся ошибку nvcc
`__int128 __s128 unsupported`. Исправление — штатные packages, без kernel edit:

```bash
conda install -y --solver=libmamba --prefix /workspace/goal54/nerve-env \
  --override-channels --strict-channel-priority --freeze-installed \
  -c nvidia/label/cuda-11.3.1 -c nvidia/label/cuda-11.3.0 -c conda-forge \
  sysroot_linux-64=2.17 kernel-headers_linux-64=3.10.0 gxx_linux-64=9.5.0
set +u
conda activate /workspace/goal54/nerve-env
set -u
export CUDA_HOME="$CONDA_PREFIX" MAX_JOBS=2 TORCH_CUDA_ARCH_LIST=8.6
export CC="$CONDA_PREFIX/bin/x86_64-conda-linux-gnu-gcc"
export CXX="$CONDA_PREFIX/bin/x86_64-conda-linux-gnu-g++"
cd /workspace/goal54/object-wireframe/NerVE/network/avg_pooling
python setup.py build_ext --force
python setup.py install
```

`set +u` вокруг stock activation нужен из-за unset `ADDR2LINE` под `set -u`.
Реальные operator Bash и exact Conda/pip freeze сохранены, включая первый
неудачный sysroot и успешный pin. CNN, weights, normalization и native CUDA
pooling source не менялись. Предложенный Torch pooling fallback не понадобился
и не реализован. Новая установка с нуля отдельно не повторялась.

Локальный Windows micromamba `--platform linux-64 --dry-run` за 120s не успел
получить полный conda-forge repodata (~286 MB partial). Cleanup подтверждён;
это ограничение предварительной проверки. Последующий реальный Linux
solve/build и CUDA import успешны и не подменяются тем Windows preflight.

Передаваемый root комплект `WORK/object-wireframe/nerve-payload.tar.gz`
содержит закреплённый source без `.git`, 3 checkpoints, 4 author examples,
train-only A/B и inverse, manifests, `native-setup.sh`, `native-run.sh`.
Bytes **19 231 275**, SHA256
`bfdc18f1a4703a9e0ab32742336d5ed1cf208a95f6578bc826b3271a771ff3ba`.
Распаковка — прямо в `/workspace/goal54/object-wireframe`.
Conda caches, Windows CLI и частичный download в payload не включены.
Bash, aria2 input, revision и native checksum manifest проверены в LF.

При конкретной неустранимой проблеме NerVE разумная альтернатива —
[PC2WF](https://github.com/YujiaLiu76/PC2WF): готовый ABC pretrained путь,
вершины и прямые рёбра; его заявленный CUDA10/Torch1.2/Minkowski0.2.9 и
patch preparation сложнее. Быстрый фактический preflight tree
`ad64052c9a8445fde1828023530b67cd0bb963f3`: все 9 weight URLs HTTP200,
малые patch/vertex/line heads скачаны с SHA; Val backbone 35.08 MB доступен.
Test preparation возвращается до чтения GT, поэтому отсутствие GT само по себе
не блокирует test. Но нужны ME0.2.9/legacy SparseTensor API и future_fstrings
codec; в текущем runtime их нет. LICENSE в tree не найден: права кода/весов
не установлены, файлы не распространялись в Git. Это резерв с проверенными
доступными весами, **не actual PC2WF и не отрицательный результат семейства**.

Итог направления 1: native actual A/B выполнен и сохранён, но готового
пространственного каркаса/parametric curves/CAD не дал. На принятом A/B полезное
сокращение ручной работы NerVE не подтверждено; в минимальную рабочую
цепочку его пока включать не следует. Адресные незакрытые вопросы — качество
raw detector на реальной округлой/неполной геометрии и устойчивость author
postprocessing к этим графам; исправление одного формата или closure этого
не доказывает. Новых обучений, моделей и параметрического перебора не запускали.
