# Обучаемые методы для аналитической геометрии комнаты

Поставка [Goal #52](../../goal-52.md), 1 декабря 2026. Пользователь получает
сравнение на исходных фотографиях, редактируемые открытые поверхности/рёбра
в Python и STEP и сохранённые результаты настоящего GPU inference.
Исследовательский объём выполнен; геометрия **PARTIAL**, физический масштаб
неизвестен. Полного автоматического контура или точности изготовления нет.
Статус независимой приёмки, аренды и публикации ведётся в единственной
[записи задачи](../../goal-52.md).
Опубликован [PR #53](https://github.com/Kwentin3/photogrammetry-to-cad/pull/53)
поверх #51; PR открыт для review. Частный комплект —
`D:/Share/Room-learned-geometry-20261201` и ZIP рядом, с manifest/verification.

## Что оказалось полезным

DeepLSD лучше восстановил наблюдаемую длину правого края двери: покрытие
66–70% у LSD выросло до 83–88%, а расстояние от наблюдаемого края до конечной
3D-линии p95 уменьшилось с 211–345 до 43–68 original px. При этом на малом
окне learned detector выбрал внутреннюю нижнюю линию вместо внешнего стыка
рамы со стеной; общего выигрыша или уменьшения ручного труда не получилось.

PxwPlanar/MoGe2 дал полезную новую принадлежность точек плоскостям. Проекция
первого стыка улучшилась с 80.71/49.04 до 61.81/19.22 px p95 на двух видимых
контрольных кадрах. Окно не улучшилось. На второй двери/стыке с потолком
конечные границы неполны, а длинное продолжение стыка не подтверждено фото.

Самое практичное дополнение нижнего оконного края оказалось классическим:
native LSD mapping нашёл ещё один наблюдаемый кусок. Его объединённая
конечная поддержка с прежним B покрывает 99.2–99.6% края без продолжения в
неизвестную область. В CAD это пять отдельных Edge: общая физическая вершина
и замкнутая топология не доказаны.

## Данные и честная граница сравнения

База — PR #51, commit `616136c4ae24eb42396da67214e81c61574a5bb4`.
Его A/B/C, разметка, облако и consumer не изменены. Повторно проверены SHA
всех 77 JPEG 4160×3120, AV scene и AV5M pre-mesh: 2 115 097 XYZ/RGB точек
без нормалей/confidence. Проверка 77 камер, 30012 landmarks и 85556 reciprocal
observations дала max разницу проекции 0.004797 original px. Все новые
результаты остаются в исходной системе AV/PLY; native OBJ axis flip не применён.

[Benchmark](../../../examples/learned-room/benchmark.json) фиксирует два узла:

| Узел | Detector/fit training | Automatic mapping | Контроль |
|---|---|---|---|
| Малое окно и стык стен | 093748/093750/093802 | 8 перекрывающихся видов | 093759/093803/093805 |
| Коричневая дверь и wall/ceiling seam | 093901/093904/093909 | 7 перекрывающихся видов | 093906/093907/093911 |

Фиксация второго узла, параметров и разметки — 08:14:24 UTC, до neural
inference. Предварительная разметка потолка уточнена по исходному фото до
предсказаний. По контрольным видам модель/пороги не настраивались.
Первый узел после #50 — известная регрессия; второй — перенос внутри той же
ранее просмотренной комнаты. Все контрольные фото участвовали в исходном
SfM/dense. Это не внешний слепой датасет и не метрологическая проверка.
У двери размечены видимые интервалы; скрытые концы не назначены GT-вершинами.

Полная [карта 27 кандидатов](learned-geometry-candidates.md) сохраняет
назначение, вход/выход, опубликованные weights, источники и основания отбора.
Резерв не объявлен некачественным из-за CAD-domain или возраста. Глубокие
фактические разборы — [PHOTO](learned-photo-lines.md) и
[GEOMETRY](learned-geometry-candidates.md); здесь их общий вывод.

## R0: разрешение и обусловленность

Native LSD2080 при прежнем semantic selector не нашёл wall_corner, как и
LSD1040. Поддержка нижнего края на training изменилась с 81.3/79.3/78.6%
до 81.9/82.2/24.8%. Одно увеличение разрешения задачу не решило.

Прямая native triangulation clicked wall_corner, без детектора:

| Пара | Угол проекционных плоскостей | Condition | Third-training p95, original px |
|---|---:|---:|---:|
| 748/750 | 0.805° | 142.35 | 17.73 |
| 748/802 | 0.876° | 130.81 | 27.19 |
| 750/802 | 0.171° | 671.27 | native cheirality rejection |

200 независимых perturbations x/y каждого конца в ±12 original px, seed52,
дали p95 сдвига бесконечной линии 3.672/1.099 scene units и изменения её
направления 62.84/55.32°. ±12 px — диагностическая амплитуда, не допуск.
Отсутствие 2D detection и нестабильность 3D — разные наблюдения; конкретный
дефект калибровки, камеры или невидимость этим не доказаны.

## PHOTO: модель, соответствия и конечная поддержка

1a использует одинаковые камеры, native undistortion/rescale и прежний
semantic selector. DeepLSD MD и официальный Wireframe checkpoint проверены
при одинаковых settings; WF — контроль domain/checkpoint, не новый подбор
по контрольным фото. Обработанный grid 1040×771, а не исходный 1040×780 preview;
аннотации преобразуются через лучи. Пороговые величины согласованы в original px.

| Detector, окно | Targets /5 | Pooled predicted→observed p95, original px |
|---|---:|---:|
| LSD1040 | 4 | 12.80 |
| LSD2080 | 4 | 13.59 |
| DeepLSD MD1040 | 4 | 30.66 |
| DeepLSD WF1040 | 4 | 43.21 |

У learned bottom выбрана неверная семантическая граница, а не только шумная
версия нужного края. На двери все три detector дают лишь right/left (2/5)
с положительной глубиной и настоящим third-reference. Остальные кандидаты
не скрыты: top/bottom не имеют требуемой третьей проверки, seam уходит за камеру.
Исправление eligibility относится ко всем arms, не улучшает модель настройкой.

| Правый край двери, три controls | LSD | DeepLSD MD | DeepLSD WF |
|---|---|---|---|
| Конечное покрытие | 66.3/70.2/69.1% | 83.1/88.0/87.4% | 82.5/87.3/86.8% |
| Observed→predicted p95, original px | 214.83/210.97/344.67 | 61.01/43.31/67.93 | 67.55/42.37/73.60 |

Это содержательное улучшение одного края. Pooled forward p95 по двум
дверным targets, напротив, LSD11.82/MD17.89/WF16.54 px. Поэтому одна
направленная метрика скрывала бы выигрыш конечной длины или недостающий край.

1b — настоящий native `automatic_structure_triangulation`, без target hints,
groups и BA. Fixed poses неизменны (max matrix delta <7e-16); actual K
совпадает с 1a. Общий SIFT/NN-ratio frontend заново триангулирует points
при фиксированных камерах: 2150→101 на окне, 2487→123 на двери.
Point-assisted line triangulation включена штатно. Это дополнительный
point-контекст, не новый SfM и не чистая two-view triangulation 1a.

| Native automatic route | Tracks, окно | Targets /5 | Дверь: tracks / targets |
|---|---:|---:|---|
| DeepLSD + exhaustive | 24 | 1: right | 8 / 0 |
| DeepLSD + GlueStick | 19 | 2: right/left | 5 / 0 |
| LSD + exhaustive | 36 | 2: right/partial bottom | не запускался |

DeepLSD/exhaustive и GlueStick сравнивают маршруты с одним detector.
GlueStick дополнительно меняет SuperPoint descriptors, NMS radius3 и
объединение близких 2D endpoints в wireframe graph: выигрыш нельзя приписать
одним GNN weights. После inference naming использует frozen training gates:
offset≤48 original px, angle≤12°, overlap≥60 px на всех трёх training.
Это учитываемая ручная семантическая помощь. Координаты raw3D не меняются.
Selected automatic wrong-targets0; неоднозначные параллельные alternatives
оставлены без объявления доказанным false/duplicate. Фоновые tracks не
считаются ложными только потому, что их нет среди пяти targets.

Дверной LSD automatic не повторялся после сохранения архива: classical matcher
control с тем же DeepLSD выполнен на обоих узлах. Door GlueStick top near-track
не проходит frozen third gate (63.38>48 px). Порог ради него не ослаблялся.

Классическое полезное дополнение — исходный LSD bottom track66, 5 views.
К прежнему B добавлен отдельный finite piece, без snap/extend/join.
Угол двух кусков1.3397°, поперечные расстояния .006538/.001443 scene units,
перекрытие по оси .032393. Конечный union имеет bottom coverage
99.34/99.63/99.24%, reverse p95 7.47/3.16/13.88 px вместо
199.91/219.33/263.30 у B. Это наблюдаемый второй кусок, не C-продление .276.

## GEOMETRY: learned membership → существующий fit → CAD

Native PxwPlanar/MoGe2 действительно выполнен на шести training frames.
Его labels/normals/depth/planarity сохранены; в геометрию AV переносится
**принадлежность плоскости**, а не предсказанный физический масштаб.
Исходный AV5M, projection/ROI/ray-plane/RANSAC/SVD owners переиспользованы.
Training intersection первых двух masks и third visible consistency
различаются. A-depth — отдельный classical control с той же visibility;
поэтому очистка видимости не приписывается learned prior.

| Первый узел | A | A-depth | Learned membership |
|---|---:|---:|---:|
| Shared spatial holdout main p95, scene units | .334875 | .322121 | .334262 |
| Shared spatial holdout side p95 | .100545 | .102526 | .089620 |
| Window pooled projection p95, original px | 25.84 | 23.67 | 26.51 |
| Styk controls759/803 p95, original px | 80.71/49.04 | 96.68/74.49 | 61.81/19.22 |

Selected/inlier points main18091/3794, side12751/4601. Острый угол fitted
planes89.3374° вычислен, прямой угол не назначен. Third visible label agreement
98.32/95.96%; outside FOV и occluded отделены от несовпадений.
Visibility — прежняя приближённая проверка 4px/.03 scene units, не независимая
истина глубины. Общее качество main plane не улучшилось.

Повторяемость проверена тремя свежими процессами на **тех же frozen training
pools**, seed42, threshold.012, 2000 iterations, OMP1. Максимальный дрейф
нормали относительно принятого fit: main .556°, side1.679°; сдвиг стыка
.00463–.00800 scene units. Accepted fit не заменён удачной попыткой.
Для точного replay нужны сохранённые indices/model и SVD; одинаковый seed
не даёт основания обещать полную детерминированность native RANSAC.

Второй узел: darkwall57920/36629 points/inliers, ceiling975/359; угловое
расхождение87.087°, visible agreement85.40/57.84%. Bottom coverage35–74%,
reverse p95 до422.8px; левый край на последнем control353.5px. Длинный seam
локально близок линии (p95 9.61/5.52/2.46px), но 37.6/37.6/63.4% его
предсказанной длины за наблюдаемым интервалом. Полный конечный контур и
материальная граница не приняты; после этого настройки не менялись.

В native маске первого093748 окно исключено, но связано с внешним фоном
через нижний/правый разрыв. **Замкнутого оконного hole модель не нашла**.
RETR_TREE сохраняет компоненты и реальные tiny holes; ConvexHull не заменяет
топологию. Отверстие CAD наследуется из ручной оконной границы #50. Это
гибридный продукт, не автоматический поиск отверстий/скрытых граней.

## Проверяемый CAD и метрики

Существующий `build_open_patch.py` не менялся. Минимальные adapters передают
новые подтверждённые координаты/finite pieces в прежний `open-patch-v1`.
Выданы и реально импортированы native STEP:

- learned surfaces: 2Face/11Edge/1Shell/1hole/1sharedEdge/0Solid, valid;
- observed union: 5 отдельных Edge/0Face/0Solid, valid;
- DeepLSD MD дверь: 2 отдельных Edge/0Face/0Solid, valid; исходные right/left
  из frozen detector selection, без соединения в проём;
- исходник Python и параметры. Изменение одного параметра t=.08 сдвигает
  corner отверстия в плоскости; площадь2.8939735→2.9640054, topology сохраняется.
  Выданный Python регенерировал ту же edited inspection.

Масштаб unknown: 1scene unit→1nominal mm в STEP — только способ представления,
не измеренные миллиметры. Внешние crops поверхностей служат показу, не
доказанным границам стен. Толщины, скрытые поверхности и solid не добавлены.

[CSV](../../../examples/learned-room/comparison-metrics.csv) содержит255
target/view/method строк, включая missing/unevaluable. Проверяются оба
направления расстояний, конечное покрытие, endpoints, число pieces и доля
за наблюдаемым интервалом. Для occluded partial references физические
endpoints не оцениваются; отсутствующая линия не получает нулевую ошибку.
Finite union считает только реальные pieces, без соединяющего сегмента.
Прежняя legacy оценка A/B/C сохранена; raw overlays и JSON лежат в частной выдаче.

## Ручной вклад, время, среда и права

Новых ответов/подтверждений владельца по геометрии0. Агент визуально выбирал
узлы, размечал видимые интервалы, давал semantic names и оценивал overlays.
Это не нулевая ручная работа. Унаследованы54 click-equivalents и15 semantic
correlations первого benchmark. Второй содержит30 training и30 control
endpoint references, но только20+21 уникальных координат; дополнительно6
semantic seeds для GEOMETRY label naming. Не считать JSON entries числом
реальных щелчков. Время ручной разметки отдельно не измерялось; ускорение
ручного труда по этому опыту не доказано. Никакой ручной подгонки 3D lines,
snap/угла90°/новой толщины не вводилось.

Одна RTX3090, готовый PyTorch2.7.1+cu126/torchvision.22.1/Python3.11.13.
Official runtime digest
`sha256:2b59b1b91885677814f78be1f8df48a25d5dc952eb6580eaecfefca510f9afd3`.
Native pylimap2.0.0/pycolmap4.2.0/pytlsd.0.0.2; actual configs/environment
сохранены вместе с source snapshot, без NVCC/обучения/CUDA rebuild.
Setup PHOTO92s, GEOMETRY79s; detector MD3frames31s с первым download,
automatic routes11–22s; geometry jobs16/17s, inference .64–1.09s/frame.
Peak allocated geometry2,501,019,136B≈2.33GiB, peak RSS второго job≈2.86GiB.
Это inference/jobs, а не полное время аренды или ручной работы.
Задания последовательно ограничены taskset6CPU/TTL; provider RAM cgroup≈120.75GiB.
20GiB RSS — наблюдаемый stop threshold, не hard memory cap.

DeepLSD code и MD/WF weights MIT; LIMAP BSD-3-Clause. GlueStick code MIT,
но native SuperPoint code/weights имеют noncommercial internal research
условия: весь route нельзя рекомендовать как коммерческий MIT-стек.
PxwPlanar/MoGe code и официальный fine-tuned checkpoint MIT с сохранёнными
уведомлениями MoGe/DINOv2 (Apache-2.0). Полные pins/weight hashes и отдельные
лицензии приведены в двух глубоких notes; weights в Git не опубликованы.
Checkpoint общий pretrained, не per-scene Gaussian optimization.

## Сохранность и продолжение

Все12 native jobs terminal, полезная работа завершена до удаления GPU.
Сохранены1890 unique payload files/657990579B, source/config/env/logs/raw
native models и оба узла. Archive546849291B, SHA
`d9bdecc40aab21cfd1f659cf2dcf8366e23deecb03819f97098b672e050ce509`.
MoGe и GlueStick отдельно проверены по SHA на owner storage. GlueStick
checkpoint был в native default cache вне task root; он найден и добавлен
в verified supplement, фактический learned inference подтверждён native log.
Полные private locators/receipts входят в выдачу, секретов в Git нет.
Устаревший SFTP transfer адресно остановлен; native HF/Xet download сохранил
тот же pinned SHA. Проверка TLS не отключалась.

Аренда удалена native destroy, отсутствие exact ID проверено: 08:11:59→09:21:58
UTC, около70 минут. Provider ledger на09:22:47 UTC показывает **$0.255**
общим instance charge; раздельного billing compute/storage/traffic нет.
Консервативная оценка по времени и полному сетевому envelope **$0.2931**,
с неиспользованным резервом **$0.4431**, ниже разрешённого **$1**.
Posted charges могут обновляться с задержкой; это не обещание неизменного счёта.

Независимая приёмка исследовательского объёма **PASS**, геометрия **PARTIAL**.
Проверены содержание отчёта/рецепта, actual outputs обоих направлений и узлов,
native CAD/редактирование, сохранность и отсутствие GPU. Локальные проверки:
AST/UTF-8/JSON/ссылки,255CSVrows, frozen benchmark/consumer byte identity,
`git diff --check`; после расширения finite union все45 legacy A/B/C строки
и JSON метрики точно совпали с принятой базой. Capture-kit CI paths не менялись.

Минимальный итоговый стек остаётся fixed AV data + native LIMAP/LSD,
существующий Open3D fit и open CAD consumer. DeepLSD и learned membership
оставлены адресными вспомогательными операциями с показанными ограничениями;
GlueStick — исследовательский резерв. Для следующего отдельного опыта
разумно изолировать native point assistance при тех же cached lines/poses:
резкое сокращение point context наблюдается, но его причинная роль в пропусках
пока гипотеза. Это предложение, не разрешение новой аренды.

Для будущего skill сохранены native API/config/pins, точный K/grid/scene frame,
различие pretrained и per-scene fit, finite bidirectional metrics, учёт labels,
неизвестного масштаба, replay support и проверенная передача в существующий CAD.
Полный новый skill/сервис/оркестратор не создавался. Продуктовый путь к
проверяемым размерам по-прежнему требует контрольного размера и адресной
досъёмки слабого стыка; этот опыт их не заменяет.
