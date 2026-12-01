# Поверхности и CAD из raw cloud: направления 2 и 3 Goal #54

Из реальных облаков A/B получены открытые CAD-поверхности и проверенные STEP:
Point-SAM → существующий analytic fit, а также отдельный нативный контроль
Open3D `detect_planar_patches`. Полная геометрия остаётся **PARTIAL**.
На A шесть Point-SAM prompts фактически дали шесть копий одной плоскости;
нативный контроль нашёл больше полезной опоры. На B оба варианта уступили
прежнему локальному #50/#52 по покрытию на общей проверке.

CAD-Recode реально сгенерировал и исполнил программы A/B в изолированном
Linux. Их первые результаты имеют самопересечения контуров и невалидную
топологию, в том числе на точном авторском commit CadQuery. Они выданы с
маркером **INVALID**. Ограниченный опыт с двумя дополнительными порядками того
же FPS-входа дал два валидных Solid для A. По заранее принятой train-only
Chamfer выбран seed2: editable CadQuery и STEP реально выполнены и прошли
roundtrip, однако пространственное качество остаётся **PARTIAL**. Для B все
три кандидата невалидны; принятого CAD нет. Подгонки к holdout и ремонта не было.

## Фактическая геометрия и проверка

Радиус согласованности A — `0.001857064`, B — `0.012` scene units.
Это настройки сравнения, не физический или производственный допуск.
A оценивается целиком, B — в frozen общей области с отдельной долей выхода
за её пределы. Coverage — доля удержанных raw-точек ближе радиуса к конечной
поверхности; обратная опора — доля сэмплов поверхности, близких к исходным raw
наблюдениям. Ни то ни другое не является независимым метрическим эталоном.

| Набор / метод | Конечный выход | Coverage | Обратная опора | p95 raw → поверхность | Вне области |
|---|---|---:|---:|---:|---:|
| A / Point-SAM + fit | 6 Face / 6 Shell; одна группа почти совпадающих плоскостей | 18.13% | 93.82% | 0.136986 | 0% |
| A / native patches + fit | 9 Face / отдельные Shell | 38.12% | 94.26% | 0.055592 | 0% |
| A / CAD-Recode seed0 **INVALID** | 25 Face / 1 Solid; невалиден | 30.29% | 17.57% | 0.019661 | 0% |
| A / CAD-Recode выбранный seed2 | 44 Face / 119 Edge / 1 Solid; valid STEP roundtrip | 38.36% | 30.97% | 0.017283 | 0% |
| B / Point-SAM + fit | 2 Face / 2 Shell, без общей границы или отверстия | 5.86% | 17.59% | 0.428327 | 0% |
| B / native patches + fit | 12 Face / отдельные Shell | 6.22% | 21.96% | 0.380820 | 0.295% |
| B / CAD-Recode seed0 **INVALID** | 36 Face / 3 Solid; невалиден | 13.79% | 8.31% | 0.253486 | 20.248% |

На A у шести выбранных native масок попарный IoU `0.8778–0.9985`;
25 935 из 30 000 точек входят сразу во все шесть. Полученные плоскости
различаются не более чем на `0.4432°`, а signed-distance difference в общем
центре не превышает `8.47e-5`. Поэтому это шесть proposals одной опоры,
а не шесть восстановленных граней. 14 вычисленных пересечений этих почти
копланарных аппроксимаций не считаются наблюдёнными рёбрами объекта.

На B prompts дали маски на 289 и 26 738 точек с попарным IoU 0.00956.
Native predicted IoU 0.954 большой маски не доказывает правильной семантики
стены. После fit получились две плоскости под 46.04° без конечной общей
границы; окно, его отверстие и полноценная связность не восстановлены.

Нативный контроль использовал те же 30 000 train-only точек каждого набора,
Open3D 0.20.0, KNN 30 normals с native consistent tangent orientation и
неизменённые defaults `detect_planar_patches` (60°, 75°, outlier 0.75,
min edge 0 / min points 0). Native OBB выбирает опору; существующий RANSAC/SVD
подгоняет плоскость с общей настройкой fit, затем сохраняется convex hull
её наблюдаемых inliers. Один запуск без перебора: A 1.58 s / B 1.46 s без времени
импорта. Нет заданных 90°, GT-границ или дорисованных скрытых сторон.

Для обоих patch-маршрутов существующий CAD-потребитель сохранил Face counts,
нулевые Solid/holes/shared edges, площадь и bounds при STEP readback.
После осмотра трёх ракурсов: на A native контроль даёт три крупных участка
и несколько мелких, с большими пропусками; Point-SAM — одну видимую опору.
На B видны несвязанные участки, крупный hull не восстанавливает проём.
Согласованность frozen #50/#52 на общей B-области отдельно посчитана владельцем
интеграции: coverage 12.48/12.55%, обратная опора 36.24/35.35%; это прежние
ручные конечные границы, а не два новых fit или независимый эталон.

У первых CAD-Recode A/B native `BRepCheck` обнаружил по два
`SelfIntersectingWire` и по две `UnorientableShape` Face. Код не исправлялся,
shape repair не применялся. Тот же дефект подтверждён на CadQuery2.5.2 и
авторском `e99a15df...` (2.5.0.dev0), OCP7.7.2. Диагностические STEP/STL
экспортированы обратно в scene frame с явным INVALID и строгим отказом
приёмки. На трёх ракурсах видны не поддержанные облаком крупные круговые
элементы A и цилиндр/протяжённые элементы B. Лучший forward p95 такого
выхода не компенсирует невалидность и слабую обратную опору.

Файлы выдачи находятся в выделенном ASCII-каталоге
`D:/Share/Spatial-reconstruction-20261201/cloud-cad`:
`point-sam`, `native-control`, `cad-recode/seed0`, `inputs`.
Там есть editable parameters/model source, native STEP, scene mesh, маски,
контекст decoder, spatial JSON и по три PNG. Полные install/job logs,
несработавшие I/O-попытки и binary environments остаются в WORK.
OBJ/STL под кириллическим Windows-путём выявили ограничение Assimp;
байт-в-байт ASCII-копии прошли чтение. Point-SAM n-gon OBJ не выдаёт triangles
этому reader; конечные метрики/виды построены из native STEP tessellation,
без нового fit или ремонта геометрии.

## Наблюдения и выбранные инструменты

| Инструмент | Проверенный исходник и контракт | Права и существенная граница |
|---|---|---|
| [Point-SAM](https://github.com/zyc00/Point-SAM) | `25f4fd9675479f3c951e830771595855ff7ed466`: raw XYZ/RGB + явно выбранные положительные/отрицательные 3D-точки → три кандидата маски и predicted IoU | Код MIT, [веса](https://huggingface.co/yuchen0187/Point-SAM) Apache-2.0. Сегментация объекта/частей не обещает разделения математических поверхностей. |
| [Point2CAD](https://github.com/prs-eth/point2cad) | `81e15bfa952aee62cf06cdf4b0897c552fe4fb3a`: четыре столбца XYZ + segment ID → fitted surfaces, clipped PLY, topology JSON. Авторский готовый образ `toshas/point2cad:v1`; CPU поддерживается. | README продолжает указывать CC-BY-NC4.0, LICENSE — Apache2.0; расхождение не устранено. Не объявляем коммерческое использование разрешённым. Он не является raw-cloud segmenter и не выдаёт STEP нативно. |
| [CAD-Recode v1.5](https://github.com/filaPro/cad-recode) | `03e3262119b38939feaa44b8368ad8db99243d47`: 256 нормализованных XYZ → Qwen2-1.5B decoder → Python/CadQuery-программа | Код и [checkpoint](https://huggingface.co/filapro/cad-recode-v1.5) CC-BY-NC4.0. Авторские CAD benchmarks не доказывают качество на комнате или деформированном Dice. |

Нативный `Point-SAM/evaluation/inference.py` содержит placeholders и
training/evaluation-forward, который выбирает prompts из GT masks. Его нельзя
использовать как основной raw-cloud опыт. Кроме того, текущий `demo/app.py`
вызывает старый API `set_pointcloud`, отсутствующий в текущем `PointCloudSAM`.
Адаптер вызывает действующий
`predict_masks(coords, rgb, prompt_coords, prompt_labels, ...)`, сохраняет
все кандидаты/оценки и явные prompts. Он не меняет ядро модели.

Для поверхностей после масок переиспользуется существующий
`fit_architectural_patch.fit_plane` — Open3D RANSAC и SVD. Результат —
аналитическая плоскость, конечный convex hull наблюдаемой опоры и пересечения
плоскостей, обрезанные обеими опорами. Hull не восстанавливает отверстия или
скрытые границы. Отдельный predicted `xyz+segmentID` сохраняется для возможного
нативного Point2CAD; oracle labels не подаются в основной маршрут.

## Фиксированные входы, нормировка и ручной вклад

Входы — только frozen `inputs/A/train.ply` (38 230 точек) и
`inputs/B/train.ply` (64 321). Удержанные 8 807/21 084 точек не подаются моделям.
Общая карточка набора имеет SHA256
`c5c88049f5ebcb109390c3b341cc2e5933356f0d3cb9f1de84f5e8caa06e1d0b`.
Физический масштаб неизвестен; удержанные точки — проверка согласованности
исходной фотограмметрии, а не независимый метрический эталон.

`cloud_cad_prepare.py` сохраняет 30 000 raw-точек, RGB, индексы в train PLY и
в исходном облаке, в том числе random8192(seed0) для CAD. Это явная адаптация
авторского mesh-sampling к реальному raw cloud; эталонная сетка не используется.
Исходные координаты сохраняются. Первоначальный Open3D0.20.0 FPS256 в NPZ
теперь **не является конечным CAD-входом**: Open3D возвращает selected set в
порядке исходных точек, а авторский PyTorch3D — в последовательности FPS.
До первого generate различие локализовано на фактических A/B и исправлено:
из тех же8192raw source IDs вызываются без изменений публичные
`sample_farthest_points_naive` + `masked_gather` из PyTorch3D
`06a76ef8ddd00b6c889768dfc990ae8cb07c6f2f`, CPUFloat32/start0/K256.
Исходники проверяются по SHA; своего FPS и сборки CUDA-расширения нет.
Старая/новая версии adapter сохранены отдельно, frozen NPZ/PointSAM/ROI не меняются.

| Набор | Центр bbox scene | Половина максимального extent | SHA256 готового NPZ |
|---|---|---|---|
| A | `[0.1535439,-0.05753335,0.0314248]` | `0.0928532` | `6cf089914839f5044c7ecf128cc4999aad0879d11be65f6f873f81cdb0c39009` |
| B | `[1.321277,-0.034112,-1.43368]` | `3.07776` | `8f9170472a3ecfb8c486e8a88551425e53bd197bdc958b59d71ab007f5e45516` |

Авторская CAD-нормировка: `normalized=(scene-center)/half_extent`.
Выходные CadQuery-координаты делятся на100, затем возвращаются в scene:
`scene=CAD/100*half_extent+center`. Это единое подобие; локального совмещения
с эталоном, выпрямления углов и подгонки размеров нет.
Point-SAM использует отдельную авторскую нормировку mean/max radius,
её параметры записаны в `transform.json`.

Фактический RGB обоих входов равномерно `[1,1,1]`. Проверка непосредственно
исходных PLY по всем30 000retained point IDs дала только `[255,255,255]` и
точное равенство `prepared_rgb=native_rgb/255`; адаптер не потерял цвет.
Это опыт с постоянным RGB, без дополнения цвета из фотографий.
Нормированные координаты имеют mean≈10⁻⁹ и максимальный radius1.0.

Prompts зафиксированы до предсказаний:

- A: шесть ближайших наблюдаемых точек к центрам сторон bbox, противоположная
  точка — отрицательный prompt; 12 пространственных prompts. Это исследовательские
  якоря, не известные labels шести плоскостей. SHA prompts
  `3fbd79237677ae91e3e1925067b84b2a4a1e3103e3e9796c9c41cb2d3a0989fe`.
- B: два семантических клика на training-фото `IMG_20261126_093748.jpg`,
  preview1040×780 `(530,275)` и `(633,275)`. Ближайшие projected train-точки
  исходного облака — `1838764` и `702224`; каждый клик положительный для своей
  маски и отрицательный для другой: четыре prompts. SHA
  `cd233a32f9f16157167ce741e2ad7ad45c7cbdb464e01d4e294307e3ed2629b0`.

До просмотра масок владелец общей приёмки зафиксировал единый порог plane fit:
A `0.001857064` (1% максимального extent frozen raw A, как у классического
контроля), B наследованный `0.012` scene units; iterations2000/seed42.
Это настройки fit, не физический допуск.
Ручные seeds, crop и fit threshold не превращаются в автоматическую топологию.

## Веса и GPU-рецепт

| Веса | Pin / размер / SHA256 |
|---|---|
| Point-SAM | `fb2cd5cd8047e3681491d82fc41b880a9a914fc8`, 1 244 245 632 B, `bfe0aa4fee2d3c08251271e597954e6a2d26209d003c724d0ff049f578410ab2` |
| CAD-Recode v1.5 | `765e8cc315a1a77bd8c69ccd0b403bad20ce35e8`, 3 087 786 824 B, `6fe6acab9baf5ce03cc529750ea0adba14d0e25df642d8642993952061a05d6c` |
| Qwen tokenizer | `Qwen/Qwen2-1.5B@8a16abf2848eda07cc5253dec660bf1ce007ad7a` |

HF API, HEAD 200 с правильными размерами и фактический range GET 1024 B проверены.
Первоначальная Windows-загрузка curl остановлена адресно по низкой скорости,
`cleanup=confirmed`; её части не выдавались за checkpoint. Полные веса затем
получены на разрешённой GPU-ноде, проверены по SHA256 и многопоточно сохранены
в постоянном owner backup `WORK/backup/weights`. Сохранённые полные копии
обоих checkpoint имеют указанные выше размер и SHA.

`cloud_surfaces_setup.sh` использует отдельный venv с базовым
Torch2.3.1/cu121, timm0.9.16 и pinned torkit3d
`235ecf60497271136f5552cb45bb7cf75ab1cb09`. Нужны nvcc, g++ и два compiler
workers. Авторы рекомендуют GCC9.3; фактические compiler/toolkit записываются.
Fused Apex LayerNorm не используется: сохраняется native PyTorch LayerNorm,
ядро и веса не патчатся. Точная конфигурация записывается в inference JSON.

`cloud_cad_setup.sh` создаёт отдельный Torch2.5.1/cu124 +
transformers4.47.1 runtime. Decoder-классы берутся без изменений из pinned
авторского notebook. Используется eager attention. Нет сборок Open3D,
PyTorch3D или flash-attn и нет CadQuery на inference-пути. Код только сохраняется.
Скрипты `cloud_{surfaces,cad}_run.sh` выполняют ровно frozen A/B с отдельными
выходами и native timeout. Actual Point-SAM занял 32 s на весь job,
вызовы модели A/B — 5.05/4.54 s, peak CUDA allocation 2 607 538 688 B.
Первый CAD-Recode job занял 51 s, generate A/B — 20.29/21.04 s,
peak CUDA allocation 3 342 024 704 B. Установка зависимостей в эти времена не входит.

На реальном CAD setup stock pip 23 отказался от wheel с нормализованным именем
`typing_extensions` в Torch index и перешёл к недоступной build dependency sdist.
Принятое штатное исправление — `pip==24.3.1` с PyPI перед тем же pinned Torch.
Оператор продолжил прерванную установку в том же prefix, сохранив исходный
setup и delta; итоговый `cloud_cad_setup.sh` содержит эквивалентную команду.
Модель, веса и параметры generate этим исправлением не менялись.

## Реально проверенный CPU CAD sandbox

На существующем разрешённом Linux собран native
[Dockerfile](../../../scripts/cloud_cad.Dockerfile): CadQuery2.5.2,
cadquery-ocp7.7.2, Python3.11.11, Debian libgl1.
Фактический image ID
`sha256:b5246b8467deecd2454a665b6f3a7589a54edbd2e9e64d31b50fdfda0dbaebac`,
размер 1 360 406 105 B. Сборка имела memory1.5GiB/CPU1/TTL600s.

Smoke с написанным вручную box100×80×60 + through-hole20 прошёл за2.8s:
7faces/15edges/9wires/1shell/1solid, native validity и STEP readback совпали.
После преобразования bbox `[0.9,1.92,2.94,1.1,2.08,3.06]`; площадь
`0.16296637061436`, объём `0.00368920355263` совпали до численного округления.
Это проверка исполнения и представления, не данных A/B.

Фактически проверенные ограничения контейнера: user65534, networknone,
readonly rootfs, единственный input mount read-only, task-output read-write,
dropALL capabilities, no-new-privileges, CPU1, memory/memoryswap1536MiB,
pids64, tmpfs256MiB и внутренний native `timeout --kill-after=5s 110s`.
Перед созданием проверяется минимум3GiB доступной памяти. Контейнер
`801c27a8836aba9aa9a285ac6101a224c85d6b103b16d2fe9dff0f08c7802396`
завершился exit0 и удалён адресно. Соседние контейнеры не менялись.

Первый smoke локализовал missing `libGL.so.1`; исправлено штатным Debian
пакетом. Следующий выявил bbox после STL-тесселяции с padding≈6×10⁻⁶.
Проверка исправлена на native `BRepBndLib.AddOptimal` без cached triangulation
и без shape-tolerance padding; геометрический допуск не ослаблялся.

`cloud_cad_execute.py` проверяет точный SHA исходника и узкий набор AST
моделирования: только `import cadquery as cq`, простые assignments/calls и
разрешённые modeling attributes. Positive fixture и пять запрещённых форм
прошли source-check. Эта проверка не является sandbox: изоляцию обеспечивает
Docker. Исполнение generated source на Windows самим loader запрещено.
SHA конкретного loader и source, image ID, Docker hard limits и terminal state
сохранены в receipts каждого actual исполнения. После чтения исходников
адресно разрешены штатные Sketch methods; строгая validity-проверка сохраняется.
Невалидная геометрия экспортируется только с префиксом `INVALID-`,
`accepted=false` и тем же отказом выполнения.

Для исключения version-only причины отдельно проверен точный авторский
CadQuery `e99a15df3cf6a88b69101c405326305b5db8ed94` (2.5.0.dev0), OCP 7.7.2.
Image ID `sha256:5844a8f7c07fb57c848b8276568da3022d28f9e55534fd5de1668ef06e45e310`,
1 361 947 012 B; образ использует общие слои исходного image.
Обе исходные программы имеют тот же native BRepCheck failure.

CAD-Recode также сохраняет `model-context-before.npz`: точные257token IDs,
attention mask с256point slots, 256float32 XYZ и исходные point IDs.
Readonly native PyTorch hooks сохраняют фактический первый вход point encoder,
все257embeddings и mask перед Qwen decoder; проверяют точное равенство вставленных
256slots нативному Fourier encoder output после BF16 cast. Нет system/history/tools
или стороннего chat prompt. After NPZ/receipt сохраняют raw tokens, class source
SHA, config, tokenizer file SHAs, token count, end marker и достижение лимита768.
На фактических A/B проверена трассировка FPS к исходным raw points:
максимальная float32-ошибка нормировки 4.06×10⁻⁸ / 3.03×10⁻⁸. Фактические hooks
подтвердили точный вход point encoder и равенство всех 256 embedding slots;
первая decoder sequence имеет длину 257. A/B выдали 349/359 новых tokens,
обе программы закончились native end marker, лимит 768 не достигнут.

## Поддержка несвязанных граней в принятом CAD-потребителе

Synthetic-only проверка двух плоскостей выявила существующий отказ
`Shell(faces)`: нативный sewing несвязанных граней возвращает Compound, который
нельзя привести к Shell. По отдельному допуску исправлен только проектный
`build_open_patch.py`; build123d/OCP не меняются. Прежний `Shell(faces)` остаётся
первым путём. При этом TypeError вызывается публичный `Face.sew_faces`,
сохраняются его нативные connected groups; каждый становится отдельным Shell
в уже существующем Compound. Если групп меньше двух, первоначальный отказ
не скрывается. Geometry/scale/topology schema прежние; грани не достраиваются.

Граница владения: JSON vertices/faces → native Face/Wire → native sewing
build123d → существующий consumer/STEP. Нового fit или владельца топологии нет.

Проверено непосредственным построением и native STEP readback на
build123d0.13.0/OCP8.0.1.1:

- Новый disjoint fixture: valid2faces/8edges/2shells/0solids/0shared edges;
  площадь и bounds сохранены. Это синтетический representation smoke.
- Frozen #52 learned-surfaces: прежние2faces/11edges/1shell/1hole/1shared edge,
  площадь и bounds совпали с прежней inspection; новый fit не выполнялся.
- Frozen #52 observed-five-edges: прежние0faces/5edges/0solids,
  bounds и native roundtrip сохранены.

## Ограниченный опыт CAD-Recode и итог

Сохранён неизменный seed0 и выполнены ровно seeds1/2, переставляющие порядок
того же frozen набора 8192 raw train points перед native FPS start0. Это
вариация порядка FPS-входа, **не** авторский paper best-of-10 с новыми сэмплами.
Новые points, fit к GT и shape repair не применялись. Все четыре программы
прошли тот же exact-author CPU sandbox; каждый контейнер завершился за
2.3–2.8 s, без OOM/timeout, затем удалён. Native generation batch занял 98 s.
Seed0 проверен byte-exact по всем 12 сохранённым файлам.

| Набор | seed0 | seed1 | seed2 | Выбор |
|---|---|---|---|---|
| A | INVALID, 25 Face | valid, 29 Face / 1 Solid, Chamfer 0.005100080 | valid, 44 Face / 1 Solid, Chamfer 0.004349573 | seed2 |
| B | INVALID, 36 Face | INVALID, 45 Face | INVALID, 25 Face | null |

Выбор сначала требует valid native geometry и STEP roundtrip, затем использует
авторскую двустороннюю mean-square Chamfer формулу: те же 8192 raw train
observations и 8192 native trimesh area samples поверхности, seed54,
normalized [0,1]. Это наблюдения, не GT mesh. Trimesh 4.5.3 соответствует
авторскому Dockerfile; установлен штатным pip только в отдельный private
target, исходные окружения не менялись. NumPy 2.4.6 и текущий SciPy cKDTree
зафиксированы для этого CPU расчёта. Holdout не использован при выборе.
В `cad-recode/{A,B}-selection.json` сохранены все кандидаты, scores/null и
native BRepCheck failures; другого перебора после них нет.

Selected A имеет native validity в нормализованном и scene frame, 44 Face,
119 Edge, 1 Solid; STEP readback сохраняет counts/bounds и площадь/объём
до численной погрешности. Три ракурса осмотрены: крупные цилиндрические и
кольцевые элементы, прямые срезы слабо поддержаны облаком. Coverage 38.36%
при обратной опоре 30.97% не подтверждает форму Dice. Это рабочий editable
CadQuery + стандартный export, с **PARTIAL** качеством геометрии. B не дал
принятого CAD, все три exact source и INVALID diagnostics сохранены.
У STL-reader watertight=false относится к triangle representation;
нативная Solid validity устанавливается OpenCascade и STEP readback.

Направление 2 доставляет редактируемые конечные открытые поверхности, но
полная топология/объект остаются частичными. Направление 3 реально выполнено
до native CAD и STEP для A; B завершён наблюдаемым отказом. Физический масштаб,
производственная точность, скрытые стороны и полная автоматическая модель
из собственной следующей съёмки не подтверждены.

Native CPU cleanup завершён: полный task workspace предварительно сохранён
в owner WORK archive (SHA256 `5b898a970f968d5803f0976f1dd326a1b0284127e1a340fb08b628e2a59fac27`),
28 временных input/output каталогов и пять дублирующих архивов удалены адресно.
После исполнения и уборки task containers отсутствуют; соседние контейнеры
не менялись. Два проверенных runtime image намеренно сохранены: они имеют
общие слои, суммарно 1 361 947 012 B, меньше разрешённых 2 GB.
Ресурсы GPU и их окончательное освобождение принадлежат общей операции Goal #54.
