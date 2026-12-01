# Goal #52: фото, детектор и автоматизация

Статус PHOTO: step 0, 1a MD/Wireframe, 1b и frozen transfer фактически
выполнены. Общего преимущества learned detector нет, но DeepLSD существенно
увеличил наблюдаемую длину правой дверной стойки. Mapping дал частичные
наблюдения. Интеграция CAD, общая приёмка и lifecycle — у root. База — frozen PR #51 commit
`616136c4ae24eb42396da67214e81c61574a5bb4`; прежняя ветка и private результаты
не меняются. Новая работа расширяет `scripts/photo_lines.py`.

## Замороженные вопросы и данные

1. Разрешение: LSD 1040 → LSD 2080, прежние три training, одинаковые камеры,
   undistortion, semantic correspondences и геометрические пороги в original
   pixels. Это классический диагностический контроль, не neural arm.
2. Геометрия стыка: native triangulation непосредственно по прежним clicked
   supporting lines; наблюдаемые концы не считаются одной физической вершиной.
3. 1a: native LIMAP DeepLSD с официальным `deeplsd_md.tar`, max dimension 1040,
   против LSD при неизменных semantic selection rules и `triangulate_line`.
4. 1b: DeepLSD+exhaustive geometric matching против DeepLSD+GlueStick на том же
   наборе из восьми видов, дополнительно LSD+exhaustive. Вход mapping — только
   изображения, их фиксированные камеры и sparse; annotations не подаются.

Mapping views frozen до neural результатов:
`093741/093743/093745/093748/093750/093752/093754/093802`.
Regression `093759/093803/093805` не участвуют в matching/подборе.
Второй узел — внешнее обрамление двери и стык тёмной стены с потолком:
detector training `093901/093904/093909`, controls `093906/093907/093911`,
mapping `093727/093730/093901/093902/093904/093909/093913`.
Его параметры/веса/правила наследуются без перенастройки; видимость и
семантическую разметку фиксирует root до inference. Это перенос внутри ранее
восстановленной сцены, не внешняя метрология.

## Step 0 — фактический результат $0

Исходный Windows B venv: native wheels pylimap 2.0.0, pycolmap 4.2.0,
pytlsd 0.0.2, NumPy 2.2.6 и OpenCV 4.12.0. Native undistortion вместе с K,
2080 по длинной стороне. Pixel thresholds и вес углового слагаемого при
отборе увеличены ×2, чтобы сохранить прежний коридор в original pixels.
Угол 12°, прежний rank и один реальный LSD segment на target; crop, merge,
изменение поз или новое пороговое tuning отсутствуют.

| Training | LSD1040: bottom support | LSD2080: bottom support | wall_corner1040/2080 |
|---|---:|---:|---|
| 093748 | 81.3% | 81.9% | missing / missing |
| 093750 | 79.3% | 82.2% | missing / missing |
| 093802 | 78.6% | 24.8% | missing / missing |

В 2080 третье фото даёт более короткий сегмент при том же правиле ранжирования.
Это не общее улучшение от разрешения. Все четыре оконных label имеют detection
на каждом training; стык отсутствует в обоих разрешениях. Native API fixture
на 2080: max ошибка конца `1.6836e-14` scene units. Повтор default1040 после
расширения скрипта дал точное равенство всех `targets` с frozen B #51.

Прямая триангуляция wall_corner без детектора:

| Пара | Угол плоскостей лучей | Condition normals | Third training p95 original px | ±12px: p95 сдвига линии / направления |
|---|---:|---:|---:|---:|
| 093748/093750 | 0.805° | 142.35 | 17.73 | 3.672 scene units / 62.84° |
| 093748/093802 | 0.876° | 130.81 | 27.19 | 1.099 scene units / 55.32° |
| 093750/093802 | 0.171° | 671.27 | native cheirality rejection | — |

Condition — отношение singular values двух нормализованных нормалей
проекционных плоскостей. Sensitivity: seed 52, 200 проб на пару, независимое
равномерное смещение каждого original x/y конца в ±12 px. Для валидных пар
оценён поперечный сдвиг бесконечной линии на середине nominal supporting
segment и acute изменение направления; не совпадение произвольных концов.
Ни одна из 200 perturbations этих двух пар не отвергнута по глубине.
Конечная поддержка и positive depth сохранены отдельно в JSON.

Вывод шага 0: LSD теряет 2D-стык при обоих разрешениях, но и пространственная
линия по трём прежним видам плохо обусловлена. Поэтому обнаружение neural
линии само по себе не устранит пространственную неопределённость. Не различены
до конца вклад положения камеры, точности clicks и неоднозначности контура;
общая ошибка не названа доказанным дефектом калибровки или невидимостью.

Private evidence: `photo/lsd2080/photo-lines-result.json`, raw detections и
training overlays; `photo/lsd1040-regression/` — проверка обратной совместимости.
Оба bounded Windows runs завершены с подтверждённой очисткой процесса;
2080 TTL120с, 1040 TTL90с, один heavy slot/2 GiB managed Commit tree.

## Знания и выбранный native маршрут

Краткий отбор PHOTO-кандидатов (это не список выполненных запусков):

| Кандидат | Вход/выход, решение и риск |
|---|---|
| [DeepLSD](https://github.com/cvg/DeepLSD) | Grayscale → learned distance/angle field → LSD segments; официальные MD/Wireframe веса, native LIMAP v2.0 wrapper. Первый detector; общий prior не гарантирует semantics или наблюдаемую глубину. |
| [GlueStick](https://github.com/cvg/GlueStick) | Два point/line wireframe → learned correspondences GNN; официальный MD checkpoint/native wrapper. Первый matcher; SuperPoint делает весь route noncommercial research. |
| [SOLD2](https://github.com/cvg/SOLD2) | Фото → points/lines и learned descriptors/matches; поддерживается LIMAP. Резерв для конкретного провала DeepLSD/GlueStick; другой detector не заменяет автоматическое mapping. |
| [HAWP](https://github.com/cherubicXN/hawp) | Фото → learned wireframe; inference/weights и отдельная интеграция доступны. Резерв: семантический архитектурный каркас не равен generic точным конечным границам. |
| [RoMa](https://github.com/Parskatt/RoMa) | Пара фото → dense correspondences; LIMAP поддерживает отдельный line matcher. Резерв под провал специализированных соответствий; dense matching — дополнительная стоимость/интеграция, не dense depth reconstruction. |
| [UPAL](https://github.com/francois141/upal) | Совместные point/line features; появился в более новом upstream LIMAP main. Резерв, не часть закреплённого v2.0; доступность нового registry не считается выполненным опытом. |

[GlueStick paper](https://arxiv.org/abs/2304.02008) связывает nodes/lines двух
wireframes через GNN, используя их connectivity; поэтому сравнение с
exhaustive geometry на том же detector сравнивает native matching routes,
а не изолирует одни GNN weights. [Официальный README](https://github.com/cvg/GlueStick/blob/7d81673/README.md)
содержит inference example и прямо описывает ограничение всего SuperPoint route.

[DeepLSD paper](https://openaccess.thecvf.com/content/CVPR2023/papers/Pautrat_DeepLSD_Line_Segment_Detection_and_Refinement_With_Deep_Image_Gradients_CVPR_2023_paper.pdf)
регрессирует distance/angle fields, затем применяет LSD к surrogate gradients.
Это learned prior внутри детектора, не semantic recognition архитектуры.
[Официальный inference](https://github.com/cvg/DeepLSD/blob/88c589d/deeplsd/models/deeplsd_inference.py)
не требует финального Ceres refinement. Native LIMAP wrapper использует MD
checkpoint, `merge=false`, `grad_nfa=true`, `filtering=normal`, `grad_thresh=3`;
multiscale false. Эти параметры и native checkpoint фиксируются до результата.
[README](https://github.com/cvg/DeepLSD/blob/88c589d/README.md) различает Wireframe
для простых интерьерных сцен и более общий MegaDepth; native MD выбран первым
как готовый совместимый маршрут. MD checkpoint — 102898193 bytes по HEAD.

[Supplement](https://openaccess.thecvf.com/content/CVPR2023/supplemental/Pautrat_DeepLSD_Line_Segment_CVPR_2023_supplemental.pdf)
отмечает наследование ограничений pseudo-GT LSD, компромисс weak-line recall
и шумных линий, отсутствие semantics. Это предметные риски, не объяснение
ещё не полученного результата. [LIMAP #58](https://github.com/cvg/limap/issues/58)
показывает, что хорошие похожие 2D detections не гарантируют много 3D tracks;
поэтому 1a и 1b принимаются отдельно.

Для mapping используются native `AutomaticStructureTriangulationOptions` и
`automatic_structure_triangulation`: SIFT/NN-ratio point context, groups=false,
bundle adjustment=false, max dimension1040, native line uncertainty
2px LSD / 4px DeepLSD. Frontend заново извлекает/сопоставляет SIFT и
триангулирует sparse points при фиксированных позах. Этот дополнительный
point расчёт является частью mapping, не замаскированным новым SfM/dense.
Исходный sparse используется для covisibility/ranges. На обоих matching arm
point context одинаков; дополнительный SuperPoint junction descriptor — часть
learned GlueStick arm. Никакие target correspondences не служат входом 1b.
Native WireframeExtractor также использует `nms_radius=3` и
`lines_to_wireframe`, объединяющий близкие 2D endpoints в feature graph.
Следовательно, при одном DeepLSD detector меняются SuperPoint descriptors,
2D graph construction/merge и matching; их вклад не отделён этой пробой.
Это native feature processing, а последующей ручной привязки/snap 3D-геометрии
не вводилось. Postselection возвращает исходные native 3D endpoints.
Native `use_point_assisted_triangulation=true` означает, что новые SIFT sparse
points могут также участвовать в line proposals/associations; это не чистая
двухвидовая триангуляция только по линиям, в отличие от 1a. `wireframe2d_th=2px`.
Флаг VP assistance штатно true, но group description отключён; наличие флага
само по себе не доказывает фактическое использование VP. Dense/A не участвуют.
OMP/OpenBLAS ограничены2; native line triangulation `num_threads=-1` сохраняет
авторский default, а не обещает общий двухпоточный предел на GPU-контейнер.

Фактические final native models прочитаны без повторного inference;
private receipt — `backup/runtime/native-model-metadata.json`:

| Arm | Input sparse → final SIFT points | Views | Max pose matrix diff |
|---|---:|---:|---:|
| Window DeepLSD+exhaustive | 2150 → 101 | 8 | 5.55e-16 |
| Window DeepLSD+GlueStick | 2150 → 101 | 8 | 5.55e-16 |
| Window LSD+exhaustive | 2150 → 101 | 8 | 5.55e-16 |
| Door DeepLSD+exhaustive | 2487 → 123 | 7 | 6.66e-16 |
| Door DeepLSD+GlueStick | 2487 → 123 | 7 | 6.66e-16 |

Во всех пяти final models одна PINHOLE camera, 1040×771,
`[fx,fy,cx,cy]=[399.1597000937207,399.1679487989886,519.6400000000001,383.49589423076924]`.
Это K после native undistortion/rescale, не исходный FULL_OPENCV K.
Сохранённый K detector arm1a совпал с automatic K точно (max diff0.0).
Actual per-arm `mapping-run-config.json`, native frontend databases/detections
и final_model сохранены. Hloc/SIFT re-triangulation — дополнительный общий
расчёт при фиксированных камерах, не новая общая SfM-реконструкция.

До просмотра neural результатов зафиксировано post-inference naming tracks:
на всех трёх training max поперечный offset≤48 original px, угол≤12°,
finite overlap≥60 original px; rank средний
`offset/4 + .2*angle - .02*overlap/4`. Это прежние spatial gates B, приведённые
к original pixels, а не подбор по результату. Все alternatives, прошедшие хотя
бы один training gate, сохраняются. Выбор best из all-training candidates
использует унаследованную ручную разметку только после inference, без новых
clicks/пар соответствий. Фоновые tracks не считаются ложными по умолчанию;
near duplicates и семантика выбранного track требуют визуальной проверки.
Режим `--associate-lines` того же скрипта работает локально по raw экспорту,
не меняет пространственные линии и не подаёт разметку в native frontend.

Для native v2.0.0 `.line_detection.method` lookup не совпадает с именем
`detector_method`; штатная явная `line_triangulation.var2d` устраняет обращение
к этому пути без патча ядра. Native subset создаётся через pycolmap
`add_camera_with_trivial_rig` / `add_image_with_trivial_frame` / `add_point3D`.
Prepared8 содержит 2150 sparse points и одну камеру; pose matrix roundtrip
max diff0.0. Native database fixture записал исходные camera/rig/frame/image IDs
без перенумерации; image IDs укладываются в int32, большой camera ID принят
native DB. Проверенный exporter #46 не переписывается.

## Среда, лицензии и подготовка GPU

Windows torch не устанавливается. CPU home preflight проведён root, но после
разрешения владельцем общего бюджета $1 выбран общий Linux GPU runtime;
root/gpu_operations создал одну ноду и владеет её TTL, бюджетом и остановкой.
PHOTO работает в PyTorch2.7.1-cu126 runtime, отдельном venv с системным torch,
≥8 GiB VRAM/RAM, batch1; это назначенный предел/оценка, фактический consumption
будет записан при исполнении. Установка —
[photo_lines_setup.sh](../../../scripts/photo_lines_setup.sh), только wheels и
официальные Python packages, без компиляции или обучения.

Pins: pylimap2.0.0, pycolmap4.2.0, pytlsd0.0.2,
DeepLSD88c589d, GlueStick7d81673,
hloc`a3e5731d7d3211bb0ea1eeaf8a759b705c154a02`.
Из-за native старых GlueStick/SuperPoint `torch.load` до imports устанавливается
`TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1`; применяются только официальные trusted
checkpoints, monkeypatch не вводится. Sparse input8 подготовлен до аренды;
дальше root/gpu_ops передаёт payload и назначает instance/TTL/предел расхода.

DeepLSD code и оба официальных checkpoints — MIT, что явно записано авторами
в [README](https://github.com/cvg/DeepLSD/blob/88c589d/README.md).
[GlueStick code](https://github.com/cvg/GlueStick/blob/7d81673/LICENSE) — MIT;
но native junction extractor использует MagicLeap SuperPoint code/weights с
[noncommercial internal research license](https://github.com/magicleap/SuperPointPretrainedNetwork/blob/master/LICENSE).
Текущий опыт разрешён как internal research; весь маршрут нельзя объявлять
MIT или свободным коммерческим стеком. Веса не публикуются. Native классический
exhaustive control не использует SuperPoint/GlueStick. Лицензии core/классического
детектора сохранены в [предыдущих notes](photo-lines-tool-notes.md).

## Первый actual 1a и исправление интеграции

Native DeepLSD MD actual на трёх окнах завершён успешно, около 31с с первым
скачиванием checkpoint (около 21с). Raw counts 276/309/185; wall_corner снова
отсутствует во всех трёх. Lower-edge support 73.4/78.1/65.2%, хуже исходного
LSD. На training overlay нижний выбранный сегмент проходит по внутреннему краю
обрамления, не по наружному wall/frame join: offset к frozen target составляет
6.0–9.6 preview px; у LSD — 0.15–3.13. Ближайшие candidates сохранены, никакие
thresholds после просмотра не менялись.

Root прогнал неизменный original-pixel regression assessor: window pooled
predicted→observed p95 LSD1040 **12.801**, LSD2080 **13.591**, DeepLSD MD
**30.656** px. Эти контрольные значения используются для отчёта, не настройки.
Разница LSD-разрешений мала по отношению к ±12px разметки; MD не доказал
преимущества и систематически выбрал другой нижний контур.

Local transfer LSD1040 выполнен за 8с; fixture `2.4089e-14` scene units.
13/15 detections: нет door_top на093901 и door_bottom на093904. Обнаружен
реальный пробел generic selector старого B: без third detection получался
Infinity, а projection за третьей камерой могла дать NaN. Теперь единственный
`select_verified_pair` требует реальный third detector reference, конечные
значения и положительную глубину; невалидные/непроверенные пары сохраняются с
reason, selected=None. JSON содержит null, не NaN/Infinity. Это исправление
интеграции одинаково для всех detector arms, без изменения порогов/весов.

Из сохранённых raw candidates выполнен `--revalidate-result` без повторного
inference. У frozen LSD1040 все выбранные 3D-концы совпали **точно**; у MD
выбранные оконные пары сохранились. Door LSD: подтверждены только right/left;
top/bottom без независимого third reference и wall_ceiling с невалидной третьей
проекцией остаются diagnostic candidates. Private paths:
`photo/window-deeplsd1040-validated/`, `photo/door-lsd1040-validated/`,
`photo/lsd1040-parity-validated/`; raw результаты сохранены отдельно.

По конкретному отрицательному MD результату root разрешил дополнительный
официальный Wireframe checkpoint: одна меняемая переменная, те же resolution,
config, selector, камеры, pre/postprocessing. Native wrapper подтвердён как
hardcoded MD; опция `--deeplsd-checkpoint wireframe` явно загружает официальный
state_dict в тот же native detector/model instance, без копирования inference
или патча ядра. URL/имя/SHA пишутся в result.checkpoint. MD файл не заменяется;
WF имеет отдельный cache. Window3 затем door3 с фиксированными WF правилами.
Это detector control; automatic native frontend пока сохраняет MD.

## Первые actual 1b: небольшой выигрыш matching, неполный результат

| Native automatic arm, Window8 / Door7 | Время actual | Raw 3D tracks | Frozen target association |
|---|---:|---:|---|
| DeepLSD MD + exhaustive geometry | 14с | 24 | right ID46; остальные4 missing |
| DeepLSD MD + GlueStick | 22с | 19 | right ID18, left ID14; top/bottom/corner missing |
| LSD + exhaustive geometry | 11с | 36 | right ID17, частичный bottom ID66; top/left/corner missing |
| Door7: DeepLSD MD + exhaustive | 12с | 8 | 0/5 после frozen postselection |
| Door7: DeepLSD MD + GlueStick | 15с | 5 | 0/5 после frozen postselection |

Дополнительный LSD+exhaustive Door7 запрошен root уже после sealed archive;
по заранее оговорённой границе не запускался. Это отсутствующий дополнительный
transfer control, не скрытый нулевой результат. Классический same8 automatic
control и LSD detector transfer фактически выполнены.

Support — 3–7 изображений в native track learned arms, 3–8 у LSD;
это не самостоятельная метрика точности. Max изменение pose matrix Window8
`5.55e-16`, Door7 `6.66e-16`. Ключевые JSON и all raw tracks выгружены до продолжения; окончательная
сохранность full native model/weights и удаление аренды остаются у gpu_operations.
На этом узле native GlueStick route восстановил дополнительно left по сравнению
с exhaustive при том же detector. Он не устранил пропуск нижнего ребра/стыка и
не дал полный оконный контур. LSD+exhaustive тоже восстановил два target,
но right/bottom; перенос на второй узел не подтвердил эффект. Успешное
выполнение и количество tracks не считаются победой.

Exhaustive right имеет два near alternatives: ID46 с покрытием target98–100%
и малыми offsets, ID35 с покрытием75–78% и offsets12–18 original px. Они
сохранены как разные физические/семантические кандидаты, не автоматически
названы дублями или ложными lines. GlueStick: по одному near alternative для
right/left. Остальные фоновые tracks за пределами пяти целей не объявлены
ложными по факту отсутствия semantic label.

Private assessment inputs:
`photo/window-deeplsd-exhaustive-associated/photo-lines-result.json` и
`photo/window-deeplsd-gluestick-associated/photo-lines-result.json`.
Native raw — соответствующие `photo/actual/*/mapping-lines.json`, включая
line IDs, 3D-концы, длины, track image/segment IDs, поддержку и pose check.
Ни один endpoint не продолжался к clicked corner. Не назначалась топология.
Ручной вклад различён: 1a сохраняет прежние15 semantic correspondences; 1b
удаляет ручные cross-image line pairs из inference, но сохраняет ручной выбор
узла/8 камер и унаследованные annotations для последующего naming/evaluation.
Root/агент визуально сверяет тип контура и кандидатов; автоматический matching
не равен автоматическому распознаванию деталей или готовому CAD.
Сравнение manual B3 с automatic8 одновременно меняет число ракурсов,
сопоставление и добавляет point assistance: их суммарный эффект нельзя целиком
приписать matcher. Наиболее ограниченное сравнение matching routes — DeepLSD
exhaustive/GlueStick на тех же8; последнее добавляет SuperPoint junction
descriptors и native 2D graph construction/endpoint merging. Это не отдельная
абляция learned matcher weights.
LSD/Deep automatic comparison сохраняет native recommended uncertainty2/4px,
поэтому это сравнение штатных конфигураций, а изолированный detector control —1a.

Classical auto bottom ID66 — правый короткий наблюдаемый участок с поддержкой
пяти видов и покрытием20.4–24.4% target. Он лежит в области пропуска manual B,
а не повторяет его левый основной сегмент. Это полезный отдельный результат
автоматизации классики. С manual B bottom его acute direction angle1.340°,
расстояния концов к бесконечной B-line0.00654/0.00144 scene units. По оси B
auto interval[-0.28029,+0.03239] от начала B: наблюдаемые участки перекрываются
на0.03239, добавляя ранее ненаблюдавшиеся в B около0.28 scene units.
Nearest endpoint distance0.03242 здесь не является gap. Линии не склеены,
не снапнуты и не выпрямлены. Визуально verified right/left automatic targets
лежат на внешнем обрамлении. Математическое объединение, CAD-топология и
неизменность физических углов не выводятся из одного такого совпадения.

## Дополнительный checkpoint и перенос — actual

WF checkpoint не исправил MD-отказ: window wall_corner0/3, нижняя поддержка
74.2/78.1/65.1%, offsets9.65/7.68/9.92 preview px. По сохранённым координатам
снова выбран внутренний край, а не наружный стык обрамления. Window WF actual
37.66с с первым download; door WF8.10с, MD8.03с на прогретом окружении.
Door LSD/MD/WF одинаково дали13/15 semantic detections и только2/5 подтверждённых
native 3D targets (right/left). Число восстановленных targets не увеличилось;
Wireframe не улучшил MD, но MD против LSD дал локальный выигрыш длины door_right
(таблица ниже). Полезный перенос automatic mapping не подтверждён: оба arm0/5.
На original контрольных фото root получил window WF pooled p9543.21px против
MD30.66 и LSD12.80. Для двух существующих door targets p95LSD/MD/WF —
11.82/17.89/16.54px; малые различия door соизмеримы с ±12px разметки и не
доказывают превосходства точности одного метода. Число targets остаётся2/5; для обоих
нулевых automatic transfer arms distance — n/a, не искусственное0/идеальныйpass.
Их единственный near-top track проходит два training gate, но на093909 имеет
mean offset63.38px, p9564.22px, поэтому frozen48px gate его отвергает.
Координаты этого track одинаковы в двух matcher arms (ID15/7); это не два
независимых успешных восстановления.

Отдельный реальный learned выигрыш — finite extent правой дверной стойки
на трёх frozen controls. Он терялся бы при сравнении только p95 существующих
рёбер или числа targets:

| Control | LSD coverage → MD coverage | LSD → MD observed-to-predicted p95, original px |
|---|---:|---:|
| 093906 | 0.663 → 0.831 | 214.8 → 61.0 |
| 093907 | 0.702 → 0.880 | 211.0 → 43.3 |
| 093911 | 0.691 → 0.874 | 344.7 → 67.9 |

WF близок к MD. Это улучшение наблюдаемого ограниченного ребра существенно
больше неопределённости разметки ±12px; скрытая нижняя/левая часть двери
не дорисовывается. Оно получено с фиксированными checkpoint/rules, а не после
подбора по door controls. Тем самым learned detector полезен для отдельной
операции extent, хотя общий оконный контур ухудшен и полной автоматизации нет.
Confirmed wrong-semantic predictions: window_bottom у MD и WF — по одному
target (внутренний край). Выбранные automatic right/left визуально соответствуют
наружному target; ID35 оставлен ambiguous alternative. Truth остальных фоновых
raw tracks не обобщается и не считается автоматически false.

Официальные веса фактически использованы и сохранены с SHA256:

- DeepLSD MD: `56e9bae263977caa289ae49802987a67d4f00f376ae7e542176c8ae0a6cc2083`.
- DeepLSD Wireframe: `6d0c1bc78f79eb9e564404e4fef797d12ab18f30ba596208cca16116c2429406`.
- GlueStick MD: `5a7013a1987978c23d71f338f3673d80f9090c4791a955c2f9e1ed4f4dbb3207`, 112588421 bytes.

GlueStick действительно загружен: native log08:31:11 фиксирует скачивание в
`~/.cache/limap/line2d/GlueStick/weights/checkpoint_GlueStick_MD.tar`, затем
door arm переиспользовал файл. Проверены файл и SHA, подготовлен отдельный
retention supplement до освобождения GPU; источник — официальная release
`cvg/GlueStick/v0.1_arxiv`, не утверждение по одному имени конфига.

Подтверждён cache-path gap в native v2.0: `LineMatcherOptions.matching_options`
присваивает `weight_path` контейнеру MatcherOptions, а `get_matcher` читает
`base_options.weight_path`; в этом arm сработал штатный fallback cache. Ядро не
патчится. В рецепте дальнейшего запуска явно задаётся поддерживаемый native
`LIMAP_WEIGHTS_PATH="$PHOTO_WORK/weights"` перед **каждым actual command**
(в caller shell, а не только внутри завершившегося setup). Это исправляет
расположение cache/retention, не меняет checkpoint или inference; выполненные
опыты не повторяются. Historical path и отдельный weight supplement сохраняются
как evidence. Actual setup SHA из input manifest остаётся
`20795486ebb8781370c38994d1b67c9a1a3e17649eb1f89874a38bec0bd5ac65`;
поставляемый setup дополнен этим явным native env для будущего воспроизведения.

Первый window inference source SHA256
`a0f2068270ba349d37760334205b4dff63c5f0088083e0366b42b9f85c26dc63`,
обновлённый thin selector/checkpoint-control source
`2b48767eb4666e769e164f7bb3053d391a3de4db85ffd0e61a42c98f6cf0f224`.
Private snapshots/receipts сохранены gpu_operations. Локальные дальнейшие
режимы revalidation/postselection/render не меняют выполненные neural inference.

Root получает candidate JSON всех arms, raw alternatives, training overlays и
отдельный `photo/window-observed-union/candidate.json`: четыре исходных manual B
edges плюс отдельный неизменный наблюдаемый auto bottom ID66. Он содержит source
hashes и приведённые выше compatibility-измерения. Это классическое полезное
наблюдение сохраняется независимо от смешанного learned результата.

Рекомендация PHOTO: сохранять LSD/manual geometric baseline и native automatic
classical route как средство добрать finite наблюдения. DeepLSD оставить
отключаемым инструментом проверки extent отдельных рёбер: дверной пример полезен,
оконный предупреждает о другом семантическом контуре. GlueStick даёт частичную
автоматизацию correspondences с указанной лицензией, но не доказал end-to-end
преимущества. Работоспособность mapping не равна semantic/CAD-автоматизации.
Следующий предметный
вопрос — воспроизводимые finite наблюдения стыка при лучшей геометрии видов,
а не случайный подбор thresholds по regression контролям. Это не требование
новой съёмки в данном Goal и не доказательство бесполезности всех learned методов.

Вне PHOTO остаются у root: общие original-pixel метрики/unknowns, native CAD
round-trip полезных наблюдений, итоговый ресурсный ledger, проверка сохранности
полного native package и удаление GPU. Текущее состояние — в
[единой записи Goal #52](../../goal-52.md).
