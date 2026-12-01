# B: линии из фото и готовых камер

1 декабря 2026. На замороженном участке малого окна получены четыре реальных
наружных ребра обрамления из трёх фотографий и фиксированных камер. Dense и
плоскости A в расчёте B не участвовали. Вертикальный стык стен LSD не выделил;
недостающее ребро не достроено. Результат B — ограниченные несвязанные отрезки,
не автоматически восстановленный проём и не готовая CAD-топология.

## Выбор штатного пути

Проверены [README релиза LIMAP 2.0.0](https://github.com/cvg/limap/tree/v2.0.0),
[инструкция для posed images](https://b1ueber2y.me/projects/LIMAP/docs/tutorials/triangulation.html),
[CPU-конфигурация авторов](https://github.com/cvg/limap/blob/v2.0.0/cfgs/structure_triangulation/default_cpu.yaml),
[native API](https://github.com/cvg/limap/blob/v2.0.0/src/limap/estimators/triangulation/functions.cc),
[статья CVPR 2023](https://b1ueber2y.me/projects/LIMAP/limap.pdf) и
[supplement](https://b1ueber2y.me/projects/LIMAP/limap-supp.pdf).

CPU-конфигурация существует: LSD, exhaustive geometric matching, без line
descriptors и групп/нейросегментации. Полный runner дополнительно создаёт
point frontend через hloc и повторно триангулирует points. Для пяти уже
сопоставленных человеком рёбер установка hloc/torch и этот расчёт не нужны.
Использован поддерживаемый native core API того же LIMAP: `pytlsd.lsd` →
выбор реального обнаруженного сегмента по замороженной семантической разметке →
`limap.estimators.triangulation.triangulate_line`. Это частично ручной опыт,
полная автоматическая pipeline LIMAP не запускалась.

В статье отмечены несогласованные концы, фрагментация, вырожденность при движении
камеры вдоль линии и отсутствие независимой геометрической проверки в двух
видах. Поэтому все три пары training вычислены отдельно, а пара выбирается по
ошибке на третьем training. Концы не считаются соответствующими физическими
вершинами. Позы не оптимизируются, ограничения прямых углов/параллельности
не вводятся. Native `triangulate_line` пересекает лучи концов первого сегмента
с плоскостью второго сегмента; возвращённые концы зависят от первого вида пары.

Практические сообщения сообщества:
[Windows #124](https://github.com/cvg/limap/issues/124) закрыт автором после
добавления поддержки Windows в сентябре 2026; старый совет WSL не является
текущим ограничением. [Triangulation speed #151](https://github.com/cvg/limap/issues/151)
сообщает о дорогой обработке даже 800 px, поэтому здесь только три training,
1040 px и пять семантических соответствий. [Own data #141](https://github.com/cvg/limap/issues/141)
показывает нулевые tracks при успешном прохождении pipeline; число найденных
features само по себе не принято за качество геометрии. Причину чужого отказа
не переносим на нашу сцену.

Исследованный main `8033773bc00704fe8ec4d12265827eae170dff9f` уже объявляет
2.1.0.dev; он не используется как исполняемая версия. Исполнение — готовый
Windows cp311 wheel `pylimap==2.0.0`, `pycolmap==4.2.0`, `pytlsd==0.0.2`,
OpenCV 4.12.0. Upstream tag `v2.0.0`, commit `4d2439d`.
Без компиляции, WSL, GPU и Linux-задач. Изолированный venv использует уже
имеющиеся NumPy/SciPy/OpenCV; глобальные пакеты не изменялись.

Проверены installed wheel metadata, вложенные license files и первичные
лицензии upstream; идентификаторы относятся к названным компонентам:

| Компонент | Фактический wheel | License identifier и первичный источник |
|---|---|---|
| pylimap | 2.0.0, cp311-cp311-win_amd64 | [BSD-3-Clause](https://github.com/cvg/limap/blob/v2.0.0/LICENSE), также `License-Expression` установленного wheel |
| pytlsd | 0.0.2, cp311-cp311-win_amd64 | [MIT](https://github.com/iago-suarez/pytlsd/blob/main/LICENSE), совпадает с вложенным `pytlsd-0.0.2.dist-info/LICENSE`; metadata не содержит identifier |
| pycolmap | 4.2.0, cp311-cp311-win_amd64 | [BSD-3-Clause](https://github.com/colmap/colmap/blob/4.2.0/COPYING.txt), также `License` wheel |
| opencv-python / OpenCV | 4.12.0.88, cp37-abi3-win_amd64 / cv2 4.12.0 | [MIT для packaging](https://github.com/opencv/opencv-python/blob/master/LICENSE.txt); [Apache-2.0 для OpenCV](https://github.com/opencv/opencv/blob/4.12.0/LICENSE). В wheel `LICENSE.txt` — MIT, `LICENSE-3RD-PARTY.txt` начинает лицензию OpenCV binary Apache-2.0; metadata указывает Apache 2.0 |

Это проверка фактических metadata/license texts, не заключение о совокупной
лицензии всех транзитивных библиотек. Их notices сохранены вместе с evidence.

Фактический BASEPY — `C:/Program Files/Python311/python.exe` 3.11.9;
`pyvenv.cfg` подтверждает `include-system-site-packages=true`.
B использовал NumPy **2.2.6**, SciPy **1.16.3**, Pillow **12.3.0** и
opencv-python **4.12.0.88** из доступного этому интерпретатору окружения.
Это не отдельное geometry-окружение и не NumPy 2.4.6.
Private evidence: `b/environment-package-metadata.json` (версии, license fields,
wheel tags, location), `b/license-evidence/` (вложенные license texts),
`b/environment-freeze.txt` (фактические версии B и зависимостей) и
`b/environment-freeze-local.txt` (успешный native freeze локальных пакетов).
Полный native `pip freeze --all` падает на унаследованном editable другого
проекта; он не исправлялся и не включается в рецепт B. Список версий получен
через native `pip list --format=freeze` и ограничен зависимостями B.

## Вход и параметры до опыта

База проекта — main `0f97f2e188bfa1404d935c392d09174f03be2870`.
Семантический участок, training и holdout заданы до расчёта в
[selection.json](../../../examples/analytic-room/selection.json).
Training: `093748`, `093750`, `093802`; holdout не открывался для настройки B.
Оригинальные JPEG 4160×3120 и проверенная модель COLMAP FULL_OPENCV из #46.
Pycolmap читает эту модель и штатно undistort-ит каждую фотографию вместе с K;
детекция идёт на полученном pinhole-изображении с максимальной стороной 1040.
Исходный radialk3 JPEG и pinhole K не смешиваются.

Пятнадцать semantic correspondences (5 targets × 3 вида) задаёт агент через
замороженные clicks. Это не автоматическое распознавание архитектурных рёбер.
Разметка отбирает LSD-сегмент, но не предоставляет его концы или длину.
Реальные 3D-линии используют только выбранные LSD-сегменты и готовые камеры;
sparse landmarks использованы исключительно для выбора положительной глубины
отдельного API-fixture, не для actual triangulation, соседей или диапазона.

Параметры выбраны один раз: LSD defaults (`scale=.8`, `sigma_scale=.6`,
`density_th=0`), сегмент ≥15 px, отклонение ≤12° от target, оба конца в коридоре
12 px, пересечение с target ≥15 px. Ранг:
`mean_offset_px + 0.2*angle_deg - 0.02*overlap_px`.
Для каждого target/вида выбирается один сегмент, все прошедшие candidates
сохранены. Из трёх пар выбирается минимум p95 расстояния проекции к бесконечной
линии выбранного LSD третьего training; конечная поддержка проверяется отдельно.
Это не случайный перебор настроек. После v1 параметры и кандидаты заморожены.

## Выполнение и результат

[Скрипт](../../../scripts/photo_lines.py) выполнил отдельный fixture с известным
3D-отрезком, спроецированным в фактические фиксированные камеры без шума.
Native LIMAP восстановил концы с max ошибкой `1.6836e-14` scene units.
Fixture проверяет API и направление преобразований; он не доказывает точность
на реальной сцене. Реальный проход занял около 8 секунд, managed owner
`heavy:photo-lines`, TTL 120 с, один OMP/OpenBLAS/OpenCV thread, общий предел
2 GiB Commit/tree; завершение подтверждено. Оплачиваемых ресурсов нет.

LSD нашёл 334/403/207 сегментов на training. Из пяти заданных targets получены
четыре во всех трёх видах. Замороженный private результат:
`b/run-v1/photo-lines-result.json`, SHA256
`22c4d8f3d2f1931fcf8a7b0f58b51cdca664c021ec8fec52e8c7512b4de2cf7e`.
Там все candidates, выбранные actual 2D-сегменты, 3D-концы по каждой паре,
K и third-training диагностика. Три training overlays: жёлтый — semantic
target, красный — обнаруженный сегмент. Фото остаются вне Git.

| Target | Длина, scene units | p95 third training, undistorted px | Доля длины target, фактически покрытая LSD по трём видам |
|---|---:|---:|---:|
| window_top | 1.50894 | 0.294 | 98.6–99.4% |
| window_right | 1.12179 | 0.351 | 96.9–99.1% |
| window_bottom | 1.22081 | 0.348 | 78.6–81.3% |
| window_left | 1.08871 | 0.747 | 93.8–96.6% |
| wall_corner | отсутствует | — | 0% |

Эти px относятся к undistorted картинке, максимальная сторона 1040; для
приёмки на оригиналах нужна прямая distorted projection, а не объявление
точного коэффициента ×4. Holdout оценивается после freeze общего кандидата.

Finite gaps между концами соседних отрезков по часовой стрелке от верхнего:
`0.03018, 0.27680, 0.04158, 0.02711` scene units. Особенно большой разрыв в
правом нижнем углу связан с укороченной наблюдаемой нижней линией. B не замкнул
эти gaps и не заменил их пересечением продолженных бесконечных прямых.
На training overlay визуально подтверждён именно наружный стык обрамления со
стеной, а не стекло или створка. Это не доказательство структурного проёма.

Полезный B результат — независимая от dense проверка направления и положения
четырёх наружных рёбер окна, с явной неполнотой нижнего ребра. Нет линии стыка
стен, общей вершины двух поверхностей, автоматической смежности или масштаба.
Эти ограничения переданы root для сравнения A/B и решения о минимальном гибриде.

## Воспроизведение

В приватном рабочем каталоге, через общий managed executor Windows:

```powershell
$BASEPY='C:/Program Files/Python311/python.exe'
# Принятое окружение BASEPY: numpy2.2.6/scipy1.16.3/Pillow12.3.0/opencv-python4.12.0.88.
& $BASEPY -m venv --system-site-packages "$B/venv"
& "$B/venv/Scripts/python.exe" -m pip install --only-binary=:all: pylimap==2.0.0 pycolmap==4.2.0 pytlsd==0.0.2
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
& "$B/venv/Scripts/python.exe" scripts/photo_lines.py --model "$MODEL" --images "$IMAGES" --selection examples/analytic-room/selection.json --output "$B/run-v1"
```

`MODEL` — проверенный original COLMAP model; `IMAGES` — соответствующие исходные
JPEG. Пути и данные не публикуются. Ни полный Meshroom, ни dense/cloud, ни
learned detectors для этого native core опыта не нужны.

Собственный исследовательский clone `$env:TEMP/goal50-photo-lines/limap`
после сохранения источников/версии и license evidence удалён. В нём не было
wheel-файлов; скачанные готовые пакеты установлены в сохранённый `b/venv`.
Private результаты, venv и evidence сохранены для проверки и упаковки.
