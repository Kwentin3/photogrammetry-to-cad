# Point-SAM и native Point2CAD в Goal56

На реальном DTU24 проверены Point-SAM → разделённые точки → native Point2CAD
fit/clip/topology на CPU. Основной learned-вход дал две частичные кривые без
общего угла; отдельный ручной контроль — три кривые и один уникальный угол,
причём одна кривая слишком коротка для полного ребра. Автоматическая цепочка
до полного cap не принята. Для комнаты B исправленный режим Point-SAM
также не восстановил первую стену. Продуктовая CAD-модель v3 ведётся отдельно
через существующие planes и явные конечные границы; её геометрия здесь не менялась.
Frozen54 сохранён. Владелец отдельно разрешил Goal56 до$1: однаGPU,
до2часов,80GiB с учётом передачи/retention/удаления; lifecycle ведёт оператор.

## Point-SAM: что установлено по исходнику

Используемый core — `25f4fd9675479f3c951e830771595855ff7ed466`,
Hydra `large` → `configs/model/default.yaml`: `PointCloudSAM`,
`eva02_large_patch14_448`,1024patches ×256points, prompt_iters5.
Выбранные веса — HF `fb2cd5cd8047e3681491d82fc41b880a9a914fc8`,
SHA256 `bfe0aa4fee2d3c08251271e597954e6a2d26209d003c724d0ff049f578410ab2`,
1244245632bytes. Прежний runtime загрузил их `strict=True`; новые веса
ради исправления режима не нужны.

[Native API](https://github.com/zyc00/Point-SAM/blob/25f4fd9675479f3c951e830771595855ff7ed466/pc_sam/model/pc_sam.py)
принимает coords,features,prompt_coords,prompt_labels,prompt_masks,multimask_output.
`multimask_output=False` выбирает token0, `True` — tokens1–3; это разные
обученные выходы, а не просто усечение тех же трёх масок.
Native `forward` начинает с одной положительной подсказки и multimask,
выбирает argmax predictedIoU, затем передаёт выбранные **raw logits** `[B,N]`
как prompt_masks, добавляет подсказки и использует single mask.
Его GT-driven sampling служит обучению/оценке; в пользовательский маршрут
его переносить нельзя.

[Внешнее авторское demo](https://github.com/zyc00/point-sam-demo/blob/3775e111632cf9c8b6ed9a3dc7e95e43ae353dab/app.py)
вызывает multi только при одной подсказке, хранит выбранный logit-кандидат
для следующего запроса. Но его импорт `point_sam.build_point_sam`,
`model-2.safetensors`, grouper1024/128 отличаются от exact core54.
README demo ссылается на pip git-установку Point-SAM, а нужного
`point_sam` package в выбранном core нет. Это свидетельство нужной
семантики, не доказательство побайтовой совместимости demo с нашими весами.

`configs/dataset/partnet.yaml` задаёт NormalizeColor(mean=.5,std=.5),
а native `evaluation/eval_kitti.py` — `(rgb/255-.5)/.5`.
Замороженный NPZ уже хранит RGB `[0,1]`; повторно делить на255 нельзя.
В exact core `evaluation/inference.py` и `demo/app.py` есть старые
противоречивые примеры; последнее вызывает отсутствующий set_pointcloud.
Поэтому контракт выбран по реальному API и train/eval preprocessing.

Cheap readback обоих frozen54 NPZ показал: **RGB весь `[1,1,1]`**,
`2*rgb-1` побайтово совпадает с rgb. Изменение нормировки цвета ничего
не меняет на этих данных и **не объясняет прежний провал**. Польза цвета
пока не проверена; для неё нужен отдельный опыт с fixedXYZ/pool/prompts.

## Изменение адаптера и повторяемость

`scripts/cloud_surfaces_predict.py` теперь различает:

- `--prompt-mode demo`: один запрос всех явных точек; multi при1point,
  single при2+; это default.
- `--prompt-mode iterative`: каждая явно записанная точка — следующий click;
  все прежние clicks и выбранные raw logits переходят в следующий native вызов.
  Коррекции не берутся из GT. Это фиксированный опыт порядка подсказок,
  не имитация новой человеческой коррекции после просмотра маски.
- `--prompt-mode legacy-multimask`: прежний запрос multi при любом числе
  подсказок; только для явного воспроизведения54.
- `--color-mode native-centered` (default), `legacy-unit`, `neutral`.
  Neutral обнуляет features, сохраняя XYZ и source IDs.

Сохраняются шаги, подсказки, candidate selection, фактический input hash
после преобразования, source IDs hash, hashes adapter/core/config и веса.
Одноточечные targets имеют3кандидата, остальные1; существующий NPZ-контракт
`[target,candidate,point]` сохраняется с ineligible `-inf` padding.
Уже существующий output отклоняется до загрузки модели.

`python -m pytest tests/test_cloud_surfaces_prompts.py -q`: **5passed**.
Проверены single/multi ветви, legacy replay и точные значения raw logits
на границе модели. Это contract test с моделью-двойником, **не** проверка
качественных масок или причин старого результата.

Следующий actual опыт: те же A/B input+prompts+weights+seed54+цвет;
отдельные outputs для legacy/demo/iterative. Сверить не только overlap,
но positive/negative click satisfaction, разделение наблюдаемых поверхностей
и primitive fit. Потом — новый объект с заранее выбранными явными prompts.
На frozen54 не строить вывод о роли RGB.

CPU-only запуск exact Point-SAM не предусмотрен выбранным core:
группировка/FPS/KNN в torkit3d вызывают CUDA kernels. Менять их на собственный
CPU-аналог ради формального inference не планируется. Прежний actual54
зафиксировал peak GPU allocated2607538688bytes на A; новая iterative
приёмка требует доступной CUDA-среды с подтверждёнными пределами.

## Point2CAD: штатный контракт и CPU-путь

Зафиксированный [исходник](https://github.com/prs-eth/point2cad/tree/81e15bfa952aee62cf06cdf4b0897c552fe4fb3a)
принимает4столбца XYZ+surfaceID, переиндексирует labels и нормирует точки:
mean → PCArotation minor-axis→X → isotropic max-span scale.
Дальше выбирает plane/sphere/cylinder/cone/INR, восстанавливает margins,
выполняет native self-intersections, clipping и topology.
Это решатель по **готовому разделению поверхностей**, не raw segmenter.

`point2cad/main.py` сам выбирает CPU при отсутствии CUDA;
`--surfaces_multiprocessing 0 --max_parallel_surfaces 1` оставляет одну
surface за раз. По default INR обучается1000steps для каждого кандидата;
малое число surfaces не равно бесплатному запуску по памяти/времени.
Авторский asset `assets/abc_00949.xyzc` — короткий oracle smoke, затем
отдельно segmentation из наблюдений. GT asset не подаётся в основной путь.

Штатные результаты: `unclipped/mesh.ply`, `clipped/mesh.ply`,
`topo/topo.json` с полилиниями пересечений и corners. Нативного STEP нет;
triangulated topology и finite CAD faces требуют отдельной проверки.
PyMesh объединяет meshes, решает self intersections и сохраняет face_sources;
замена этого этапа простым concatenation не является Point2CAD trimming.
Native corner detector сравнивает координаты пересечений на exact equality;
отсутствие corners не доказывает отсутствие геометрического стыка.

Минимальный поддержанный автором runtime — готовый `toshas/point2cad:v1`
либо следование `build/Dockerfile`/`build/colab_build.sh`.
Свежий registry manifest: digest
`sha256:b6dc9be28750a433077cf4cee4b71a0173c3f1a9af0f5efd1e0274af883e0719`,
linux/amd64,64layers,12912367418compressedbytes; config digest
`sha256:2154ec46ec69609c18ebc2ae5998004ed156f5ba091b0bd8f35d3dc88d438099`,
created2023-08-14. Это inspection метаданных, не скачанный/проверенный runtime.
Авторский Docker использует Python3.7, PyMesh `384ba882`; Colab — Python3.9
с numpy1.23.5. PyMesh требует CGAL/Boost/GMP/MPFR и native build;
новый source build — существенная работа, а не маленький pip install.
Большой размер готового образа — ограничение хранения/передачи,
не доказательство невозможности алгоритма или CPU.

Для CPU smoke согласован отдельный task-owned Linux container,
1.5CPU/3GiBRAM/noExtraSwap/pids128, TTL15min, named docker stop/kill;
сначала import+pymesh self-intersection, затем штатный asset.
Host MemAvailable перед запуском не менее4GiB; runtime без сети,
nonroot, read-only inputs. Согласованный native pull: TTL20min,
task disk/cachepeak≤35GiB, hostfree≥30GiB; ранний throughput check.
После наблюдаемого роста expanded layers root уточнил собственный бесплатный
disk-envelope до45GiB, сохранив minfree30GiB; native guard останавливает pull
при40GiBgrowth. TTL3600s самого pull и CPU3GiB/1.5CPU/900s не расширялись.
Windows Docker не используется. Actual RAM/время пока неизвестны;
3GiB — предел опыта, а не доказанная потребность Point2CAD.

## Новый A: отдельный ручной контроль

После input freeze DTU scan24 выбран серебристый слуховой cap: три реально
видимые поверхности top/front/right и три взаимных стыка, без задней/нижней
оболочки. Исходник — Tola MVS l3 photogrammetric cloud, а не structured-lightGT.
На фото25 вручную выбраны **три inset quadrilaterals** внутри обшивок;
это явная ручная сегментация для контроля решателя, не основной Point-SAM путь.

`point2cad_prepare_manual.py` принимает сохранённые observationXYZ/sourceIDs
и projectedpixels от владельца calibrated input, проверяет их hashes и
совпадение sourceIDs, применяет только ручные полигоны. Камера и fitting
здесь не реализуются повторно. Получено18034точки: top2512/front8763/right6759.
Native XYZ не трансформировались, `manual-input.xyzc` имеет SHA256
`a217fec20604b6d1c15c0d83508e9495d8a00d961bccdfd543a72e6c911c6e01`.
Прямое наложение labels/полигонов на исходное фото осмотрено: выбранные
области внутри соответствующих трёх видимых обшивок.
Проверка existing `fit_architectural_patch.fit_plane` (RANSAC2000/seed42,
threshold.75nativeunit) дала p95residual top.291/front.163/right.321;
99.96–100% точек в этом пороге. Это поддерживает планарную согласованность
выбранных ROI, но не доказывает истинные внешние границы или независимую точность.
Углы нормалей53.65/52.89/69.29° сохранены как есть:90° не навязаны.
GT не использован. Finite CAD consumer этих поверхностей ведётся отдельно.

## Подготовленный actual Point-SAM пакет

Существующий `cloud_cad_prepare.py` подготовил35329rawROI → random-seed0
30000наблюдений; sourceIDs сохранены. Frozen белый input имеет SHA256
`d28b000efeb3dbe203932d2558ceffa24f9e2c3523495f8f80073540805e992b`.
Tola MVS RGB на A также весь255: наличие RGB-полей не означает цветную съёмку
в самом cloud. Это факт входа, не диагноз неудачи модели.

Для отдельного controlled RGB опыта разрешён featurevariant:
`cloud_surfaces_photo_color.py` использует **сохранённую калиброванную проекцию**
владельца входа и nearest pixel исходного photo25; не вводит свою камеру.
Ровно те же XYZ, pool,sourceIDs и точки подсказок проверены на равенство.
Photocolor `[.0235,1]`, SHA256variant
`1431897523e40ce8e3fcaaa2ba507aed80b5a94187960d330847311393476fd4`.
Это цвет одного фото, не nativeMVScolor: закрытые/фоновые точки получают
цвет переднего изображения; visibility здесь не реконструирована.
Белый frozeninput не изменён.

До inference вручную зафиксированы3targets(top/front/right), по4явных clicks:
positive на данной поверхности, negative на двух других видимых обшивках,
второй positive. Clicks связаны с наблюдаемыми sourceIDs через sourcephoto25,
не с fitted/oracle labels или GT. Порядок и все координаты заморожены.
Варианты legacy/demo получают все4clicks одновременно; iterative — префиксы
1→2→3→4 с native raw-logit feedback. Разница этих двух опытов явна.

Окончательный пакет для рассмотрения:3.69MBauthor-source/config/license,
cachednativewheel+freeze, Awhite/Aphoto/B inputs+prompts, adapter и7штатных
вызовов (180s/call, seed54, fused-layernormfalse):

- Aphoto: legacy-multimask/demo/iterative с одинаковыми centeredfeatures.
- Aphoto iterative-neutral: только features меняются; XYZ/pool/prompts/mode те же.
- B: frozen54 input/prompts, три режима с одинаковыми whitefeatures.

Native torkit3d submodule `235ecf60497271136f5552cb45bb7cf75ab1cb09`,
cachedwheel `torkit3d-0.1.2-cp310-cp310-linux_x86_64.whl`,604891bytes,
SHA256 `ad8d252e7485ce52e99434ec4dbda238eca06bfbfaf8008b1a63292bf06661ba`.
ABI: CPython3.10, Torch2.3.1/Torchvision0.18.1, CUDA12.1.1/cuDNN8.9.0.131,
NumPy1.26.4; base image digest
`sha256:a22a1fca37f8361c8a1e859cd6eb6bd9d1fb384f9c0dcb2cfc691a178eb03d17`.
Перед inference обязательны actual ABI/import+tinyCUDAFPS gate и strict weights
load; новая сборка kernels на GPU не нужна. Веса1.244GB остаются отдельно
в проверенном хранилище.

Actual ABI/import+tinyCUDAFPS gate прошёл на RTX3090sm86:
CPython3.10.14/Torch2.3.1/CUDA12.1, compiled torkitSHA совпал с retained.
Native setup занял10s; все7inference —48s walltime17:30:01→17:30:49UTC.
Job exit0/cleanupconfirmed, после завершения GPUidle1MiB/0%.
Strict weights load выполнялся самим реальным inference перед predictions.
Полный archive и238файлов сохранены, размеры/SHA/NPZCRC проверены оператором;
все7NPZ+JSON и фактические input bindings прочитаны локально. GPU удалена.
Это подтверждает inference/retention, а качество приведено ниже.

Прямая оценка сохранённого native B54 через `cloud_surfaces_assess.py`
подтвердила289/26738selectedpoints и удовлетворение всех4clicks, несмотря
на известную неполную геометрию. Поэтому click satisfaction не используется
как замена проверки surfaces/границ. На новом A отдельные manual inset
supports будут оцениваться только после inference; вне inset labels неизвестны.

### Actual mode/color comparison

Сохранённые tensors совпали по coords/features/sourceIDs в modepairs;
neutral изменил только features. B legacy воспроизвёл даже SHA256
`native-masks.npz`54: `5208db45234500a01b6ec8a4af09e3d4c5aa1e995b6735e576c3ee43d96a82e8`.

| A mode | native selected top/front/right | Fit holdout p95 top/front/right, nativeunits | Hull intersections |
|---|---|---|---|
| Legacy multi,4clicks |2073/16724/10994 |.337/7.862/4.469 |2, без shared topology |
| Demo single,4clicks |1015/11377/2100 |.244/.404/.360 |0 |
| Iterative photoRGB |548/14670/6742 |.266/1.713/.346 |0 |
| Iterative neutralRGB |283/20998/689 |.276/34.022/.308 |0 |

Все clicks удовлетворены, но top/right опоры неполны. На осмотренном overlay
demo разделяет три видимые обшивки с большими пропусками; iterative расширяет
right, сужает top и загрязняет front. Neutral относит часть right к front.
В3D сохранены наблюдаемые точки. Отсутствие пересечений опорных hull —
конкретный оставшийся разрыв finite assembly; Point2CAD проверяется отдельно.

Manual inset conditional IoU(top/front/right), без labels вне inset:
demo .478/.992/.364; iterative .261/.947/.880; neutral .135/.675/.120;
legacy .889/.916/.800. Это не независимый GT. После подозрения на фон root
проверил исходные ROI через existing full-scene nearest-depth owner:
443/1054/1205visiblepoints, нормали отличаются на.083°/.050°/.138°,
99.77–100% остаются в.75nativeunit. Смешение фоновой roof этой проверкой
не подтвердилось; right angles/convexity не добавлялись.

На B demo дал35/13987, iterative40/22139точек. Первой маски недостаточно
для принятого100point fit minimum; side-mask holdout внутри.012sceneunit
только24.1%/19.5%, finiteconnections0. Исправление режима **не устранило**
прежний провал B: считать его установленной причиной нельзя. Цвет в B54
постоянный; новый controlledRGB опыт A не объясняет этот старый результат.

До native Point2CAD и без использования GT выбран **A-demo** по training-only
plane consistency(.244/.404/.360), а не iterative с frontp951.713.
Это известная multiview regression с ручными prompts, не blindbenchmark.
Manual контроль остаётся отдельным входом. GPU после полного nativearchive
и localreadback7predictions удалена оператором; CPU анализ независим.

## Native CPU runtime: состояние доставки

Первый20min-envelope pull exactauthorimage остановлен адресно через4m42s:
steady network~4.5MB/s означал~48min для12.9GB. Native Docker подтвердил
`context canceled`, unitPID=0/exit130, временные layers убраны самим Docker,
диск вернулся к baseline. Соседи/daemonconfig/prune не менялись.
Это не запуск Point2CAD и не доказательство непригодности CPU.

Проверен меньший официальный альтернативный dependency путь: PyMesh v0.3
cp37linuxwheel15.3MB из [releases](https://github.com/PyMesh/PyMesh/releases/tag/v0.3).
Он отличается от exact384ba882 и требует Python3.7+TorchCPU/Open3D/VTK и
проверки sharedlibs. Выбран точный готовый authorimage: меньше новой
неопределённости, без CGALbuild или patches. Второй nativepull разрешён с
TTL60min. Pull завершился примерно за50min, без source build или core patches;
после него выполнены criticalCGALsmoke и все три native CPU runs.

До запуска обнаружен memory/density gap в native `create_grid`:
planegrid≈14641cells, native upsample≈8N, затем хранятся список distances
и concatenatedmatrix. Для крупного stocklabel N7944 однаfloatmatrix≈3.72GB,
больше3GiB-envelope ещё до imports/второйmatrix. Предсказуемый OOM ради
неизменённого stockasset не запускается. Разрешён одинаковый fixedrawsubset
seed56, ≤512observedpoints на label для author00470/manual/main;
labels/XYZ/sourceIDs сохраняются, solver/core/1000INRsteps не меняются.
Это **downsampled author rehearsal**, не stockexamplePASS.

`point2cad_sample.py` сохранил по1536точек во всех трёх входах:
author SHA `d25a1ae6950c8cbfe8b4ed23cc115f10123e2eea6526782c4dc3145751044d44`,
main-demo `cbeb6061e0e1f1df953e68d7bec5f3fed3553306ab76f0b37474d3b3286a9d32`,
manual `66a9608907cdec3aeb542122891ee0b5c626fc6fb6995959ad1f05a2a94a6c20`.
Native export owner `cloud_surfaces_fit.py` дополнен companion sourceIDs;
affected-demo export сохранил прежние XYZC и geometry parameters.
Порядок actualCPU: critical CGAL import smoke → author rehearsal → main
native predicted labels → manual control, без настройки main после oracle.

### Actual CPU результаты и граница вывода

Runtime по факту: Python3.7.10, NumPy1.21.5, Torch1.13.1+cu117 с
`cuda_available=false`, Open3D0.17.0, PyVista0.38.6. Critical smoke обнаружил
пересечение двух треугольников, разделил их на8faces и сохранил face_sources.
Подготовка fixedsubset выполнялась Python3.11.9/NumPy2.2.6; выбранные исходные
IDs и неизменённые XYZC сохранены, поэтому вход не зависит только от seed.

| Вход,512points/label | Walltime | Clipped vertices/faces | Native curves | Raw / unique exact corners |
|---|---|---|---|---|
| Author00470, downsampled |91.3s |11195/20300 |2 |0/0 |
| Основной A-demo |84.0s |7635/14514 |2 |0/0 |
| Отдельный manual A |91.8s |5594/10565 |3 |3/1 |

Все контейнеры exit0/OOMfalse. Во время author run прочитан cgroup memory.peak
1030770688bytes, во время main —991608832bytes; это наблюдавшиеся значения,
не сохранённый итоговый high-water после удаления cgroup. Предел3GiB действовал
всюду. Нормировка вызвана самим `point2cad.utils.normalize_points`; helper
`point2cad_restore_frame.py` восстановил input frame без собственной PCA,
регистрации или нового fit: replay≤3.65e-8normalized, inverse≤6.52e-6inputunit.
SHA256 фактического normalizer: `67ebf7b4437c6f70f6a8e2b4163baf6ea854f5fb265104dabbc06a219572926f`.

Осмотрены native clipped meshes в3D и native curves поверх sourcephoto25.
Main кривые длиной25.75/8.79nativeunits (~88.6/23.7projectedpixels) не образуют
три полных стыка. Manual дал65.37/10.96units и крошечный третий участок
0.262unit/~0.92px. Три raw corner entries — дубликаты одного3Dpoint;
raw topology не исправлялась и не дедуплицировалась, unique count дан отдельно.
Даже manual здесь не принят как полный cap или готовый CAD/STEP.

Это положительный контроль работоспособности native solver и получения
частичной topology из чистых ручных опор. Main/manual используют **разные
observed subsets/sourceIDs**, хотя правило512/seed56 одинаковое: это не
опыт, в котором поменялись только labels. Неполноту нельзя свести к одной
установленной причине; одновременно остаются coverage, segmentation,
ограниченная плотность и конечные границы. DTU structured-light reference
не использован в target inputs, prompts, fits или native runs.
Author00470 имеет авторские surface labels и служит отдельным контрольным
примером; ручные DTU labels также остаются отдельным контролем.

### Практический штатный рецепт

Все пути ниже абсолютные; команды выполняются non-root пользователем на Linux
с уже работающими Docker и native systemd user owner. Перед расчётом нужны
≥4GiB MemAvailable; сохраняйте disk reserve,
согласованные TTL и отдельные новые output directories. Windows Docker не нужен.
Author source pin —81e15bfa952aee62cf06cdf4b0897c552fe4fb3a, image digest указан выше.

```bash
# MAIN_FIT is output from existing cloud_surfaces_fit.py on A-photo-demo.
python3 scripts/point2cad_sample.py \
  --input "$MAIN_FIT/point2cad-input.xyzc" \
  --source-ids "$MAIN_FIT/point2cad-source-ids.npz" \
  --max-points-per-surface 512 --seed 56 --out "$IN"

# AUTHOR is the pinned upstream checkout; SCRIPTS is this repository's scripts.
mkdir "$OUT"
IMAGE=toshas/point2cad@sha256:b6dc9be28750a433077cf4cee4b71a0173c3f1a9af0f5efd1e0274af883e0719
docker create --name "$CASE" --runtime=runc --network none \
  --cpus 1.5 --memory 3g --memory-swap 3g --pids-limit 128 \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,nosuid,nodev,noexec,size=128m \
  --mount "type=bind,src=$AUTHOR,dst=/author,readonly" \
  --mount "type=bind,src=$IN,dst=/inputs,readonly" \
  --mount "type=bind,src=$SCRIPTS,dst=/tools,readonly" \
  --mount "type=bind,src=$OUT,dst=/out" --workdir /out \
  --env PYTHONPATH=/author --env HOME=/tmp --env PYTHONDONTWRITEBYTECODE=1 \
  --env OMP_NUM_THREADS=1 --env OPENBLAS_NUM_THREADS=1 --env MKL_NUM_THREADS=1 \
  --env NVIDIA_VISIBLE_DEVICES=void --entrypoint /bin/bash "$IMAGE" -c \
  '/opt/conda/bin/python -m point2cad.main --path_in /inputs/input.xyzc --path_out /out --surfaces_multiprocessing 0 --max_parallel_surfaces 1 --seed 2023 && /opt/conda/bin/python /tools/point2cad_restore_frame.py --author /author --input /inputs/input.xyzc --native-out /out --out /out/scene'
systemd-run --user --unit="$CASE" --property=RuntimeMaxSec=900 \
  --property=KillMode=control-group --property=TimeoutStopSec=30 \
  "--property=ExecStop=-/usr/bin/docker stop --timeout 10 $CASE" \
  /usr/bin/docker start --attach "$CASE"
```

Проверять нужно terminal unit, `docker inspect` (exited/exit0/OOMfalse/PID0),
native meshes/topology и scene/frame.json; после timeout — адресно остановить
свой container и подтвердить окончание до повторного запуска. До `docker rm`
сохранить outputs/logs/inspect и проверить локальное чтение/хэши.
Ручной контроль готовит `point2cad_prepare_manual.py --fit-threshold .75`:
native XYZC/sourceIDs плюс plane-inspection.json через существующий fit owner.
`selection_semantic_sha256` — SHA256 canonical parsed JSON (sort_keys,
separators `,`/`:`, UTF-8/ensure_ascii=false); raw SHA также сохранён.
Actual public-helper replay дал прежние plane records/angles без изменений.

### Retention и завершение ресурсов

CPU archive15934706bytes/53files, SHA256
`11e37f6b2ed834c009940683223a5bd50bbdc033bd6dbdf3f98c9bdb9d6450c0`;
локальные size/SHA/JSON/mesh/topology readback прошли. Сохранены все raw outputs,
inputs/sourceIDs, source archive, точные native commands, image inspect,
normalizer transforms и terminal container inspect. Четыре собственных
контейнера удалены после readback; все units/guard имеют PID0. Состояние failed
первого намеренно отменённого pull очищено адресно, journal сохранён.
По явному решению root сохранён reusable author image cache25372410692bytes,
immutable digest тот же; сервиса/аренды нет, hostfree55573516288bytes>
30GiBreserve. Общий prune, соседние containers и daemon config не затрагивались.

Лицензии: Point-SAM MIT, выбранные weights Apache2.0.
Point2CAD README говорит CC-BY-NC4.0, LICENSE — Apache2.0;
противоречие не снято. Исследовательский тест не разрешает делать вывод
о коммерческих правах или включать чужие weights/data в публичный Git.
