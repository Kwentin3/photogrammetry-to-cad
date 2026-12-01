# Learned geometry: отбор и проверяемый маршрут Goal #52

## Продолжение в Goal #54

Карта ниже сохраняет решения **на момент #52**. Новые фактические статусы
не означают повторной проверки остальных 27 систем. Общий результат новой
работы — [пространственная реконструкция](spatial-reconstruction.md).

| Кандидат | Новый фактический статус #54 |
|---|---|
| NerVE | Native CUDA и четыре авторских примера + реальные Dice/room выполнены. Raw 3D-графы получены, сильно фрагментированы; postprocess реальных наборов не завершён. Цельный каркас не принят. [Evidence и конкретные ограничения](cloud-wireframe.md). |
| PC2WF | Проверены official weights и actual test path без обязательного GT. Legacy CUDA10/Torch1.2/MinkowskiEngine0.2.9 не установлен, реальное качество неизвестно. Альтернатива для каркаса остаётся резервом. |
| Point-SAM | Реальный native inference → finite surfaces → STEP на двух frozen clouds. На Dice шесть масок дали одну группу почти совпадающих плоскостей, reserved support 18.13%; на комнате две поверхности, 5.86%, проёма/конечного стыка нет. [Surface/CAD notes](cloud-surfaces-cad.md). |
| Point2CAD | Уточнён официальный Docker/source путь: segmented XYZ → clipped meshes и topology JSON, не готовый STEP. Image около12.9GB compressed; не установлен в ограниченный CPU-cache и не запускался. Это граница текущего эксперимента, а не доказательство непригодности метода. |
| CAD-Recode v1.5 | Actual A/B decode/native context/FPS и exact-author CQ execution выполнены. Выбран Aseed2: valid44Face/1Solid/STEP, coverage38.36% при обратной опоре30.97%, качествоPARTIAL. B все3invalid. Никакого ремонта source/подгонки к holdout. |
| PlanarSplatting | Fixed COLMAP/Metric3D → actual5000-step optimization/merge на A/B. A53/B99 native planar instances, dense final mesh и raw rectangles сохранены отдельно. B16.14% поддержки в общей ROI, открытый CAD29Face; A transfer слабый(.56%), CAD selection0. GeometryPARTIAL. [Structural notes](structural-room.md). |
| Open3D planar patches | Native контроль на тех же30k train points, без prompts/GT/90°/перебора, доведён до открытых STEP: A9patches, reserved support38.12%; B12patches,6.22%. Partial поверхности и пропуски, не замкнутые детали. |

AdaptivePS, BrepGaussian, TopoGS, Cloud2BIM и другие резервы не становятся
проверенными от того, что выполнен родственный метод. Окончательный стек
по #54 заранее не закрепляется.

## Исторический результат #52

Подготовлен отдельный опыт **learned plane membership → неизменённые AV5M →
плоскости в исходной сцене**. Оба узла реально прошли native inference,
AV mapping, spatial fit и контрольные фото. На первом стык стал ближе к
наблюдениям, но крупная ошибка остаётся; оконные границы не улучшились.
На втором плоскости получены, перенос полноты конечных рёбер не удался. Frozen
A/B/C из `616136c4ae24eb42396da67214e81c61574a5bb4` не меняются.

## Компактная карта кандидатов

Основание — [прежний реестр](../../../research/README.md), адресные S15–S18
[архивного исследования](../../../research/archive/video_to_cad_research_2026-11-11.md)
и полный [issue #52 с двумя ревью](https://github.com/Kwentin3/photogrammetry-to-cad/issues/52).
Ссылки ниже — первоисточники. «Резерв» означает изучен для отбора, не установлен
и не проверен на этой комнате. Глубокая техническая квалификация сделана для
PxwPlanar; остальным не приписывается проверенная установка, лицензия весов или
непригодность только на основании domain shift.

| Кандидат | Вход → выход; решение для этого опыта |
|---|---|
| [LIMAP 2.0](https://github.com/cvg/limap/tree/v2.0.0) | Заданные фото/камеры → 3D lines/groups. Native frontend/API — основной владелец PHOTO и PxwPlanar; holistic BA с изменением камер и ограничениями ортогональности исключён из GEOMETRY. |
| [DeepLSD](https://github.com/cvg/DeepLSD) | RGB → learned distance/orientation fields → LSD segments; реальный PHOTO inference выполнен, [отдельный отчёт](learned-photo-lines.md). Детектор и автоматическое сопоставление оцениваются отдельно. |
| [GlueStick](https://github.com/cvg/GlueStick) | Пары фото/point-line features → joint matches. Native LIMAP-кандидат автоматизации; это PHOTO, не второй геометрический опыт. |
| [SOLD2](https://github.com/cvg/SOLD2) | RGB → line detection/descriptors/matches; доступен через LIMAP/Kornia, резерв как альтернативный PHOTO-frontend, без дублирования основной проверки. |
| [HAWP](https://github.com/cherubicXN/hawp) | Изображение → junctions/2D wireframe, имеются pretrained режимы. Native LIMAP предусматривает ручную установку; резерв при конкретном дефиците выбранного детектора. |
| [RoMa](https://github.com/Parskatt/RoMa) | Пара изображений → dense learned correspondences; не готовая семантическая 3D-wireframe модель. Резерв дополнительного matching, требующий отдельной проверки применения соответствий к линиям. |
| [SuperPoint/LightGlue](https://github.com/cvg/LightGlue) | Локальные признаки/фото → sparse matches; полезны точечному frontend, сами по себе не определяют конечные материальные рёбра. Прежний резерв не означает готовый стык с Meshroom. |
| [PxwPlanar](https://github.com/alpayozkan/PixelwisePlanarity) | Одиночный RGB → planarity, normals, depth и plane labels; официальный four-head MoGe checkpoint и native LIMAP API. Реально проверен на двух узлах до AV5M planes/контрольных проекций; частичное улучшение первого стыка, полнота второго не принята. |
| [MoGe-2](https://github.com/microsoft/MoGe) | RGB → camera-space points/depth/normals/FOV; backbone выбранного PxwPlanar. Самостоятельный depth-only опыт не нужен: pretrained геометрия здесь используется для сегментации, её метры не становятся масштабом AV. |
| [PlaneRecTR](https://github.com/SJingjia/PlaneRecTR) | Single-view RGB+K → plane masks/parameters/depth; модели ScanNet-v1/NYUv2, код Apache-2.0, опубликованы pretrained weights. Резерв: авторская Python3.7/Torch1.10/Detectron2 и MSDeformAttn CUDA build требуют отдельной готовой среды; это конкретная стоимость интеграции, не вывод о качестве. Лицензия весов отдельно не квалифицирована. |
| [ZeroPlane](https://github.com/jcliu0428/ZeroPlane) | Single-view RGB → segmentation/planar depth/mesh, публичный Dust3R checkpoint и indoor/outdoor evaluation. Обоснованная альтернатива при отказе PxwPlanar; требует Detectron2 и custom MSDeformAttn build. Код MIT, условия checkpoint отдельно ещё не квалифицированы. |
| [Point-SAM](https://github.com/zyc00/Point-SAM) | Point cloud + prompts → point masks, pretrained local demo, indoor/outdoor benchmarks. Резерв для иной гипотезы: сегментация непосредственно AV5M; требует выборки/FPS/KNN и учёта prompts, не выдаёт аналитические поверхности без дальнейшего fit. |
| [NerVE](https://dongdu3.github.io/projects/2023/NerVE/) | Нормализованное облако → volumetric edges → parametric curves; реальная альтернатива облачным рёбрам. Резерв, не отрицательный результат на комнате: нужны проверенные weights/inference и обратное преобразование объекта/crop в сцену; этого опыта пока нет. |
| [PC2WF](https://github.com/YujiaLiu76/PC2WF) | Raw cloud → vertices/edges; опубликован pretrained ABC-путь, авторы также исследовали real-world данные. Резерв из-за конкретного legacy CUDA10/Torch1.2/MinkowskiEngine0.2.9 стека и patch-preparation, а не одного предположения о CAD-domain. |
| [Point2CAD](https://github.com/prs-eth/point2cad) | XYZ + segment IDs → fitted surfaces, edges/topology. Резерв после получения сегментации; не заменяет raw-cloud segmentation. Сохраняется архивный вопрос расхождения README/LICENSE; коммерческие права не установлены. CAD-domain сам по себе не причина исключения. |
| [CAD-Recode](https://github.com/filaPro/cad-recode) | Облако объекта → исполняемый CadQuery code; есть v1/v1.5/cadrille checkpoints и Dockerfile. Резерв реального crop-опыта, если нужна program reconstruction: нормализация, sampling, генерация/исполнение и обратное положение требуют предметной проверки, качество архитектурной сцены неизвестно. |
| [PlanarSplatting](https://icetttb.github.io/PlanarSplatting/) | Multi-view RGB/cameras + depth/normal observations → оптимизированные planar primitives; интерьерный ScanNet/ScanNet++ профиль. Резерв при недостатке независимых masks: нужен реальный learned prior и контроль его вклада; per-scene optimisation сама по себе не второй learned arm. |
| [AdaptivePS](https://github.com/MCHU-1999/AdaptivePS) | Развитие PlanarSplatting с SAM3/DA3 и custom rasterizers для sparse indoor/outdoor capture. Резерв: опубликованный рецепт CUDA12.8/Python3.12/Torch2.10 и несколько расширений существенно больше готового inference; это не подтверждение меньшего качества. |
| [BrepGaussian](https://github.com/yjx2851/BrepGaussian) | Multi-view RGB/edges + fine-tuned SAM masks → двухэтапная GS optimisation → labeled PCD → analytic fitting. Реальный learned компонент есть в SAM; резерв из-за нового двухэтапного расчёта и custom CUDA rasterizer. BRep README обещает surfaces/wireframes/meshes, не доказанный STEP комнаты. |
| [TopoGS, именно arXiv2607.16838](https://arxiv.org/abs/2607.16838) | Multi-view segmentation/topological constraints → совместная planar/GS optimisation, ScanNet++. Резерв по статье; наличие законченного воспроизводимого inference/checkpoint не квалифицировано. Не подменять одноимённым другим репозиторием. |
| [2DGS](https://github.com/hbb1/2d-gaussian-splatting) | Posed RGB → per-scene surfels/mesh; полезный surface reconstruction резерв. Сам по себе без идентифицированного pretrained prior не закрывает learned arm; поверхность не эквивалентна B-Rep. |
| [VGGT](https://github.com/facebookresearch/vggt) | Multi-view RGB → cameras/depth/point maps. Контекст/резерв при доказанном недостатке наблюдений; fixed77-camera AV baseline сейчас сохраняется, новый общий SfM benchmark не нужен. |
| [MapAnything](https://github.com/facebookresearch/map-anything) | Изображения и optional camera/depth conditioning → scene geometry. Резерв для реконструкции, не готовые конечные инженерные контуры; новый inference в этом сравнении не запускался. |
| [Depth Anything 3](https://github.com/ByteDance-Seed/Depth-Anything-3) | Multi-view RGB → depth/cameras/scene; ранее был отдельный опыт #49. Он не заменяет actual аналитическую проверку #52; повтор не назначается без конкретного геометрического пробела. |
| [SAM2.1/GroundingDINO](../../../docs/auto-masks.md) | RGB/text → object masks; actual прошлый опыт #12 на другом материале. Это сегментация нужного объекта, не доказанные plane labels/границы комнаты; резерв под конкретную операцию. |
| [PolyFit/CGAL](https://doc.cgal.org/latest/Polygonal_surface_reconstruction/index.html) | Облако с plane assignments/normals → compact polygonal reconstruction; классический контроль при дефекте границ, не learned arm. |
| [COLMAP](https://colmap.github.io/)/[OpenMVS](https://github.com/cdcseacave/openMVS), [MicMac/MMVII](https://github.com/micmacIGN/micmac) | Другие владельцы SfM/dense, уже сохранены в реестре. Не нужны для подмены фиксированного AV5M reference; прежние исследования остаются историческими, не новыми запусками. |
| Коммерческий Scan-to-CAD | Резерв готовых пользовательских операций; конкретный продукт/API/checkpoint в #52 не квалифицирован. Новый сервис/подписка не является необходимой частью этого опыта. |

## Почему выбран native PxwPlanar

[LIMAP v2.0.0](https://github.com/cvg/limap/tree/4d2439df9af6cb0547b59386f64fe1222eeabb18)
закрепляет `pxwplanar@06c997dc22fa6d90c9e5629dd56c37db70e7e4a9`.
Прочитаны wrapper, dataclass options, base detector, native segmentation и
MoGe model/infer. Public
`detector.detect_plane_mask_with_normals(Path)` возвращает **четыре** результата:
labels, camera normals, metric depth, binary planarity mask. Общий base-class
docstring с двумя результатами не описывает конкретный PxwPlanar override.
[Конкретный wrapper](https://github.com/cvg/limap/blob/v2.0.0/src/limap/image/groups/planelib/pxwplanar/model.py).

Веса — full fine-tune MoGe-2 ViT-L, 335.6M параметров. Training data в
[model card](https://huggingface.co/alpayozkan/pxwplanar-moge2-planarity):
ScanNet++ (реальные интерьеры), Hypersim (synthetic interiors), SYNTHIA/VKITTI2
(synthetic outdoor). Не приписываем этому checkpoint Structured3D/Matterport.
PlaneRecTR проверен отдельно как ScanNet-v1/NYUv2, ZeroPlane — как
indoor/outdoor framework; название метода не доказывает обучение каждого
checkpoint на всех интерьерных датасетах.

Code PixelwisePlanarity и MoGe fork — MIT. **Веса отдельно**: опубликованная
HF-карточка/лицензия также MIT, с сохранёнными уведомлениями Microsoft MoGe и
Apache-2.0 DINOv2. Это не лицензия всех остальных библиотек или датасетов.
Собственные фото не требуют скачивания gated ScanNet++/ground truth.

Native defaults: `num_tokens=1600`, `planarity>0.3`, normal 5°, relative depth
0.025, ≥8 matching neighbours, minimum500 pixels. Важная семантика: 0.025 —
2.5% **локальной предсказанной depth**, не расстояние0.025 AV scene units.
Native model wrapper уменьшает RGB до512×768, затем native LIMAP растягивает
signals к входному grid. Этот aspect/resize является свойством существующего
пути, не добавленным улучшением. Внешний input1040×780 ограничивает расход
памяти region growing, не даёт сети «оригинальное разрешение4160».

Region growing использует **PyTorch conv2d/F.unfold**, затем CPU
`cc3d.connected_components`; CuPy, custom CUDA compile и NVCC не требуются.
LIMAP включает native PyTorch SDPA и выключает xformers attention. Публичный
API допускает CPU, но модель/checkpoint не укладываются разумно в Windows2GiB
Job; CPU не используется как искусственный критерий непригодности.

[Статья PxwPlanar](https://arxiv.org/html/2609.13246v1), §§3.2–3.4,
4.6 и приложение B, отдельно предупреждает об ошибках depth/normal prior и
малых/тонких плоскостях. Есть существенная version boundary: статья описывает
обучение только planarity head при frozen backbone, тогда как карточка
выбранного released checkpoint описывает full fine-tune epoch1. Native resize
также отличается от paper training476×644. Здесь проверяется **конкретный
released checkpoint через native LIMAP**, не точная реплика paper benchmark.

## Пакет исполнения и ресурсная граница

Подготовлены [setup](../../../scripts/learned_planes_setup.sh),
[native inference adapter](../../../scripts/learned_planes.py),
[AV mapping/fit](../../../scripts/fit_learned_planes.py) и
[второй frozen seed selection](../../../examples/learned-room/door-selection.json).
Отдельные узкие операции приёмки —
[visibility accounting на frozen indices](../../../scripts/assess_learned_membership.py)
и [передача inherited topology в прежний CAD consumer](../../../scripts/learned_planes_to_cad.py).
Это thin adapters: plane membership принадлежит native detector,
камеры/проекция — `visible_patch_camera`, visibility — `roi_mask`, RANSAC/SVD,
ray-plane и plane intersection — существующему `fit_architectural_patch`.
Нового CAD consumer, модели масштаба, geometric optimizer или owner камер нет.

Python3.10–3.12; подготовленный общий image Torch2.7.1/cu126 runtime достаточен
по native API `torch>=2.0`. Авторская полная conda environment — Python3.10.19,
Torch2.9.1/cu128; совместимость нашего image должна подтверждаться actual
imports/inference, она не заявляется только по version range. Ubuntu20.04+
(glibc≥2.31) нужна выбранному Open3D wheel. До аренды проверены PyPI metadata:
все девять дополнительных pinned packages имеют py3-any/cp311 Linux x86_64
wheels, включая Open3D0.19.0 (~447.7MB) и cc3d3.26.1 (~4.69MB).
MoGe submodule закреплён `8147f21883be489543e47e7a4d6134833ef992c7`,
utils3d — `3fab839f0be9931dac7c8488eb0e1600c236e183`.

HF revision `c09bd3361e64ff0dec473d6adc9456472e698d97`, файл `model.pt`,
1,342,557,559 bytes, SHA256
`305325096a80f541e430ccbb1b6581af67b3ef9d3c92f8d9384dc7aaae9f3952`.
Metadata получена непосредственно из HF API; setup проверяет скачанные байты.
Native full checkpoint не вызывает legacy fallback загрузку второго base model.

На GPU передаются шесть training JPEG:093748/093750/093802 и
093901/093904/093909, frozen benchmark и adapter. Фото/control views не
публикуются. AV5M/scene остаются локально. Batch1; геометрическая часть
планируется на24GiB VRAM, ≥32GiB RAM, ≤8 CPUthreads. До actual measurements
ожидание peak<12GiB VRAM — **оценка**, не measured requirement. Резерв диска6GB
покрывает checkpoint/env/cache/outputs; initial checkpoint+wheels transfer
примерно1.85GB плюс общие PHOTO dependencies. Setup≤15min, шесть inference
≤10min — планирование, не обещанная скорость. Concrete native inference job
получил TTL900s на узел и адресного process owner; общий stop/backup reserve
остаётся у GPU operations. Lifecycle/оплата/удаление
принадлежат единому запуску Goal52 с общим пределом$1, не отдельной аренде.

```bash
# After PHOTO setup, same task-owned venv, ready Linux CUDA runtime.
bash scripts/learned_planes_setup.sh
"$PHOTO_WORK/venv/bin/python" scripts/learned_planes.py \
  --images "$INPUT_IMAGES" --benchmark examples/learned-room/benchmark.json \
  --checkpoint "$GEOMETRY_WORK/weights/model.pt" \
  --out "$GEOMETRY_WORK/first" --node first
# Second: other input folder, fresh output second, --node second; same weights/options.
```

Выдача: native labels/normals/depth/planarity mask NPZ, точный inputPNG,
display segmentation JPEG, original/input SHA, размеры, время и peak CUDA.
`inference.json` и environment freeze выгружаются до остановки ноды.
`--out` обязан быть пустым. Windows подготовка ограничивалась чтением,
metadata и syntax checks; тяжёлый Torch inference на ней не запускался.
Actual Linux setup завершился за79s: Python3.11.13, Torch2.7.1+cu126,
TorchVision0.22.1, CUDA tensor preflight, native PxwPlanar imports и официальный
checkpoint SHA прошли. Первый room inference затем завершился отдельным
native job за16s; три image calls заняли1.093/0.769/0.640s. Peak CUDA allocated
на каждом кадре2,501,019,136 bytes (~2.33GiB); это не полный framebuffer peak
и не гарантия такого расхода на иных размерах. Получены17/23/13 plane labels;
число labels само по себе не свидетельствует о качестве.
Локальный AV mapping использует уже существующий geometry Python/Open3D;
недостающий OpenCV4.12.0.88 добавлен штатным pip `--target` только в частную
task-owned папку, без изменения прежнего venv. Imports и CLI проверены под
общим Windows executor; ресурсоёмкий fit получает отдельный heavy owner/TTL.

## Что проверяет перенос в геометрию

Labels живут на resized **исходном distorted image grid**. AV projection уже
учитывает radialk3; к его пикселям применяется лишь известное отношение размеров.
Чужие learned intrinsics/metric depth не используются как AV calibration или
физический масштаб. Поэтому K не надо переоценивать или подменять.

На первом узле semantic label выбирается максимумом overlap с frozen training
ROI A; поддержка дальше берётся из полного learned label, не обрезается ROI.
На втором узле заранее заморожены шесть semantic clicks: по wall/ceiling на
трёх training видах. Это post-inference label selection, не prompts модели.
Наследуемая разметка и шесть clicks явно учитываются; полной автоматизации нет.

First-two-view label intersection + прежняя visibility формируют AV support.
Та же20×20 cell spatial split применяется **до** прежнего RANSAC/SVD с0.012
scene-unit threshold. Третий training view даёт agreement, контрольные views
не участвуют в fit. Выход включает support PLY, residual median/p95, support
span, непринудительный угол, конечные segmentation boundary polylines OBJ.
Последние — границы предсказанной membership, не доказанные материальные кромки.
Бесконечное пересечение плоскостей не считается восстановленным конечным ребром.
Дополнительно first-node adapter может читать сохранённые spatial holdout
indices A: new plane проверяется на **тех же** опорных точках, независимо от
новой membership. Это отделяет улучшение положения плоскости от удобного
исключения неудобных точек learned mask. Cloud/scene SHA сверяются с A.

Основной A-default был без nearest-depth visibility; новый путь использует
visibility=True. Поэтому отдельно читается сохранённый классический A-depth-v2
с теми же cloud/cameras/threshold и visibility=True, **без нового RANSAC**.
Оба baseline plane оцениваются на тех же frozen A holdout indices наряду с
новым plane. Эффект learned membership/ширины полной маски нельзя приписывать
только включению visibility или предсказанной глубине/нормалям.

Для сопоставимости пяти целей adapter сохраняет отдельные hybrid `edges`:
новые planes + прежние manual window corners через существующий ray-plane;
стык — intersection с прежним manual visible extent. Это **не** автоматическое
определение четырёх границ окна сетью и не экономия54 прежних clicks. Их можно
оценить прежним `assess_analytic_patch` на всех frozen controls; собственные
native segmentation boundaries остаются отдельным выходом с явными пропусками.

Ожидаемый полезный сигнал: более распределённая опора соседней стены и меньший
стыковой drift без ручного расширения ROI; отсутствие label на узкой стене,
плохая согласованность видов, ложная segmentation или прежний drift являются
отрицательным реальным результатом. Learned membership отделяется от
последующего классического fit. Масштаб unknown, скрытые стороны/90°/толщины не
добавляются. Если useful geometry получена, её CAD переход выполняет прежний
consumer #51; успех маски или import этого не доказывает.

## Actual первый узел: частичное улучшение стыка

Нативные masks, точные resized inputs и контрольные наложения просмотрены.
Поле окна исключено из стеновой mask, но в actual093748 label2 оно соединено
с внешним фоном через разрыв снизу/справа: замкнутое native window hole не
получено. Два сохранённых внутренних контура этого label — малые дырки
площадью8/7.5previewpx², не окно. Нижние границы упираются в диван/предметы
и имеют разрывы; side label включает сложные окклюзионные границы.
CAD-hole ниже берётся из inherited manual contour, не из этой mask.
Полностью самостоятельная топология окна/двух стен не доказана.

Первая CPU попытка остановилась **до RANSAC** на float→int cast слишком далёких
out-of-FOV проекций. Bridge адресно исправлен: сначала проверяется finite
pixel-grid range, затем перевод в индексы. Executor подтвердил cleanup.
Единственный завершённый fit сохранён как `fit-first-v2`; его RANSAC support
зафиксирован NPZ и после просмотра controls не переотбирался. Время fit ~9.7s,
один thread, managed Windows2GiB Job; weights/thresholds/scene не менялись.

| Геометрия | Main wall | Adjoining wall |
|---|---:|---:|
| Selected AV points | 18,091 | 12,751 |
| Train / RANSAC support | 14,438 / 3,794 | 10,322 / 4,601 |
| Third-view raw overlap, denominator=all selected | 89.04% | 52.84% |
| Third-view label agreement among co-visible points | 98.32% | 95.96% |
| Own spatial-holdout median / p95, scene units | .026650 / .328882 | .015417 / .115269 |
| **Same frozen A holdout**, learned median / p95 | .027577 / .334262 | .007864 / .089620 |
| Same frozen A holdout, A-default median / p95 | .028740 / .334875 | .006177 / .100545 |
| Same frozen A holdout, A-depth median / p95 | .030440 / .322121 | .008530 / .102526 |

Learned masks расширили пространственную опору, особенно adjoining wall:
support spans2.440×1.732 scene units вместо прежних1.013×.283. Это не
равнозначно лучшей плоскости: main shared-holdout p95 не улучшился относительно
visibility-matched A-depth. Raw third-view overlap нельзя считать чистой
межвидовой несогласованностью: из18,091 main points лишь16,385 co-visible
(19 вне кадра/за камерой,1,687 occluded), совпали16,109; из12,751 adjoining
лишь7,022 co-visible (5,421 вне кадра,308 occluded), совпали6,738. Видимые
несовпадения276/284. Это approximate reconstructed-cloud visibility прежнего
владельца4px/.03, не независимая depth truth. Пересчёт выполнен отдельно на
сохранённых indices и не запускал новый RANSAC.
Получен острый неориентированный угол89.3374°, без принуждения90°.

На трёх старых regression controls оценены **все пять** hybrid targets:
14 evaluated, 1 corner вне кадра, 0 invalid projections, 0 missing. Полнота
здесь обеспечена также унаследованными manual corners/visible extent, поэтому
это не доказательство автоматического закрытия пропуска B.

| Target / control | A-default p95 px | A-depth p95 px | PxwPlanar hybrid p95 px |
|---|---:|---:|---:|
| Window pooled predicted→observed | 25.84 | 23.67 | 26.51 |
| Wall corner093759 predicted→observed | 80.71 | 96.68 | 61.81 |
| Wall corner093803 predicted→observed | 49.04 | 74.49 | 19.22 |
| Wall corner093759 observed→predicted | 80.21 | 94.30 | 61.37 |
| Wall corner093803 observed→predicted | 46.52 | 69.60 | 17.47 |

Это положительный, но ограниченный сигнал **membership + broader support +
classical fit**, при том же inherited semantic assistance. На093759 стык
остаётся смещён примерно на62px; окна не улучшились. Различия окон в несколько
пикселей не объявляются выигрышем при uncertainty±12px. Learned monocular
depth/normals влияют на grouping, но не считаются измеренной геометрией AV.
Изолировать отдельно планарность/normal/depth heads этим опытом нельзя.

Actual артефакты сохранены приватно: native `actual/first`, fitted
`fit-first-v2/geometry.json`/support indices/PLY/boundary OBJ и
`assessment-first/metrics.json` с контрольными изображениями. В Git входят
только код, настройки и обезличенный отчёт; фотографии/модели не публикуются.
Тонкий `learned_planes_to_cad.py` подготовил обычный `open-patch-v1` input
прежнему consumer: две fitted faces, inherited manual window hole и один
shared edge. Старые внешние display crops проецируются на новые planes/joint;
они явно остаются unmeasured crop, без толщин/достроек. Native CAD/STEP
приёмку выполняет основной агент через прежний `build_open_patch.py`.

## Actual второй узел: перенос без настройки, частичная геометрия

Second native job завершился за17s; image calls1.141/0.741/0.915s,
тот же peak allocated2,501,019,136 bytes. Checkpoint SHA, benchmark SHA и все
шесть segmentation parameters совпадают с first. Из frozen выбора выполнены
ровно шесть semantic clicks для label post-selection; сеть не получала
размеченных границ. Никакой настройки по second controls не было.
Operations также зафиксировал second native peak process RSS~2.86GiB;
это наблюдение конкретного job, не гарантированный минимум RAM. Два fit и
два visibility assessment прошли локально в2GiB Windows managed Job; все
принадлежащие этой части процессы завершились с подтверждённой cleanup.

| Геометрия | Dark wall | Ceiling |
|---|---:|---:|
| Selected / train / RANSAC support | 57,920 / 46,811 / 36,629 | 975 / 767 / 359 |
| Spatial holdout count | 11,109 | 208 |
| Own holdout median / p95 scene units | .005143 / .036601 | .010827 / .106657 |
| Support spans, scene units | 2.551×3.713 | 2.288×.734 |
| Third-view agreement among co-visible points | 85.40% | 57.84% |

Угол87.0871° сохранён, 90° не назначались. Visibility пересчитана на frozen
indices без RANSAC: dark wall57,920 points →38,544 вне кадра,710 occluded,
18,666 visible,15,941 label match; ceiling975 →688 вне кадра,0 occluded,
287 visible,166 match. Таким образом ceiling имеет121/287 видимых mismatch/
non-planar points и слабую AV опору, а не «17% межвидовой согласованности»:
17% — лишь raw ratio ко всем975 точкам. Frozen fit не изменён.

Оценены все15 target/view pairs hybrid, без invalid projections. Pooled
predicted→observed p95=51.71px, но отдельная полнота показывает существенный
провал. На controls093906/093907/093911 wall-ceiling local visible p95
9.61/5.52/2.46px (reverse9.59/5.61/2.50). Одновременно37.6/37.6/63.4%
предсказанного конечного сегмента лежит **вне наблюдаемого longitudinal
интервала**: на093911 его продолжение пересекает проекцию двери/комнаты и
даёт ложное видимое продолжение на overlay. Это не подтверждённая материальная
кромка. Хорошее local alignment не
доказывает корректную конечную extent; она отдельно остаётся не принятой.

Door-bottom coverage63.9/74.1/35.4%, reverse p95=40.69/33.85/422.80px.
Door-left на093911 имеет reverse p95=353.53px. Эти большие пропуски связаны
в том числе с сохранением видимых, обрезанных окклюзией концов первого train,
а не их незаметным продолжением до скрытого полного проёма. Верхнее ребро
имеет forward p95=57.26/19.47/37.02px. Параметры или support после оценки
не переотбирались. Доказан запуск переноса и получение пространственных
плоскостей; полное восстановление finite door/seam geometry не доказано.

Native masks и093911 контрольное наложение просмотрены. Masks различают
dark wall, ceiling и дверь; внешние маски имеют окклюзионные разрывы и внутренние
контуры, которые сохранены как RETR_TREE hierarchy и OBJ polylines. Резюме и
geometry artifacts — приватные `actual/second`, `fit-second`, `assessment-second`.
Остаются общая CAD-приёмка, сохранение/освобождение GPU и итог основного Goal;
отдельный опыт геометрии не объявляется полностью принятой моделью помещения.

Передача основному агенту: обычный `cad-input/model.json` подготовлен из
frozen first fit и retained A topology, без нового RANSAC. Его надо реально
прочитать прежним `build_open_patch.py`, экспортировать и перечитать STEP;
эта операция и публикация всего Goal принадлежат основному агенту. Приватные
native inputs/NPZ, accepted support indices, geometry/assessment JSON, OBJ/PLY,
failed-cast log и оба environment/source recipes сохранены. Source checkouts и
изолированная локальная OpenCV dependency остаются task-owned материалом для
воспроизводимости, не фоновыми процессами. Удаление GPU и общий backup ledger
проверяются единым operations-владельцем.

Если PxwPlanar actual inference недоступен, сначала адресно проверяются native
imports, checkpoint-head compatibility, SDPA и memory. Обоснованный метод той
же гипотезы — ZeroPlane; его Detectron2/MSDeformAttn и weight terms должны быть
квалифицированы отдельно. Отсутствие этих условий в текущем budget означает
конкретный BLOCKED, не доказательство неработоспособности learned геометрии.
