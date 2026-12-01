# Goal #52: learned-геометрия против классического baseline

Единственная текущая запись [issue #52](https://github.com/Kwentin3/photogrammetry-to-cad/issues/52).
1 декабря 2026: **исследовательская поставка выполнена и опубликована**,
независимая приёмка PASS, геометрия PARTIAL. Допуск «бюджет 1 доллар» включал
аренду, диск и трафик. Новые расходы для завершения не нужны.

## Цель и границы

Проверить ценность learned компонентов для поверхностей, конечных рёбер,
контуров, связности и ручной работы на точной базе #51. Обязательны R0,
PHOTO 1a/1b с classical control, отличное learned GEOMETRY, frozen второй
узел, finite метрики, CAD полезного результата, рецепты, независимая приёмка,
сохранность, уборка и stacked PR + ссылка из issue. Отрицательный реальный
опыт допустим; пропущенный обязательный опыт не считается готовым.

A/B/C и разметка #50, позы/облако, Meshroom/AV, старый solid builder и native
open CAD consumer сохранены. Новый оркестратор/сервис, обучение и CUDA rebuild
не создавались. Unknown scale, скрытые толщины и границы не выдумываются.
Фото/weights/raw evidence/доступы остаются вне Git.

## Проверенная база и решения

Ветка `goal/52-learned-geometry` начата от точного head PR #51
`616136c4ae24eb42396da67214e81c61574a5bb4`. PR #51 открыт; stacked base —
`goal/50-analytic-reconstruction`. Старые PR не меняются.
SHA всех77 JPEG, AV scene и AV5M pre-mesh (2115097точек) проверены повторно.
77 камер/30012 landmarks/85556 reciprocal observations, max projection
delta0.004797 original px. Исходная AV/PLY система сохранена.

Первый узел — малое окно/стык: training748/750/802, regression759/803/805.
Второй — дверь/тёмная стена/потолок: training901/904/909, controls906/907/911.
Benchmark/видимые интервалы/6semantic seeds заморожены08:14:24UTC до inference.
Automatic mapping8/7views исключает controls. Это известная регрессия и
перенос внутри ранее просмотренной комнаты; controls upstream участвовали
в SfM/dense. Внешняя слепая метрология не заявляется, настройки по controls
не менялись. Скрытые концы двери не назначены физическими вершинами.

## Выполненный объём

- R0: LSD2080 против1040; стык0/3 в обоих. Bottom training2080
  81.9/82.2/24.8% против81.3/79.3/78.6%. Прямая clicked corner triangulation:
  angle.171–.876°, condition131–671, third p9517.73/27.19px;
  третья пара cheirality reject. Seed52/200 perturbations ±12px показали
  неустойчивость3D отдельно от отказа детектора.
- PHOTO1a: actual DeepLSD MD/WF против LSD с frozen1040/K/selector.
  Window pooled p9512.80/13.59/30.66/43.21px (LSD1040/2080/MD/WF).
  Learned bottom — внутренний край, corner отсутствует. Door right coverage
  66–70→83–88%, reverse p95211–345→43–68px: полезный выигрыш одного края.
- PHOTO1b: actual native mapping без target hints. Window Deep/exhaustive
  24tracks/1target, Deep/Glue19/2, LSD/exhaustive36/2. Door Deep8/0, Glue5/0.
  Same-detector classical matcher control выполнен на обоих узлах. Общий
  SIFT point-assisted контекст и дополнительный SuperPoint/2D graph route
  GlueStick описаны; чистый GNN causal вывод не делается. Позиции/K сохранены.
  Naming после inference использует frozen training annotations и учитывается
  как ручная помощь; raw3D не подгоняется.
- GEOMETRY: actual native PxwPlanar/MoGe2 на6frames, learned membership
  перенесён прежним fit на AV5M; depth не присваивает физический масштаб.
  First styk p9580.71/49.04→61.81/19.22px; main holdout/окно не улучшены.
  A-depth control отделяет visibility effect. Third visible agreement
  98.32/95.96%. Frozen второй узел выполнен, конечные контуры/seam не приняты.
  Native window mask разомкнута; CAD hole ручной, не learned topology.
- Три свежих RANSAC процесса на тех же frozen pools/seed42 дали дрейф нормали
  до.556°/1.679°, стыка до.008 scene units. Accepted fit не заменён лучшей
  попыткой. Support/model сохранены; одинаковый seed не обещает детерминизм.
- Практический classical результат: B + исходный autoLSD bottom piece без
  snap/extension/join. Coverage99.2–99.6%, reverse p957.47/3.16/13.88px.
  Это5 отдельных Edge, не C-экстраполяция и не замкнутая Wire.
- Native CAD: 2Face/11Edge/1hole/1sharedEdge/0Solid, valid STEP. Параметр
  t=.08 изменил площадь2.89397→2.96401, выданный Python воспроизвёл edit.
  Отдельно valid5Edge observed union и2Edge learned door. Consumer неизменён.
- Единый отчёт, карта27кандидатов/лицензии/pins, глубокие notes и255 строк
  comparison metrics с missing/unevaluable, исходники и actual raw сохранены.

## Ручной вклад и ограничения

Унаследованы54 click-equivalents/15 semantic correlations первого узла.
Второй:60 endpoint references,20training+21control уникальных координат,
плюс6 GEOMETRY label seeds. Визуальные разметка/отбор/наименование выполнены
агентом; новых ответов владельца0. Время ручной работы отдельно не измерялось,
его экономия не доказана. Аннотации не подаются automatic inference, но
используются после него. Missing не получает нулевую ошибку. 1scene unit→
1nominal mm только формат STEP; точность изготовления не принята.

## Ресурсы, сохранность и уборка

Одна RTX3090 instance63468038,08:11:59→09:21:58UTC, около70минут.
Ставка$0.222222/h с40GBdisk. Native destroy/отсутствие exact ID проверены.
Posted ledger09:22:47UTC **$0.255** общим instance charge; billing может
запаздывать. Conservative full с сетевым envelope$0.2931, с unused reserve
$0.4431<$1. Все12 native jobs terminal; новых удалённых расчётов не осталось.

Verified payload1890files/657990579B; archive546849291B SHA
`d9bdecc40aab21cfd1f659cf2dcf8366e23deecb03819f97098b672e050ce509`.
MoGe/DeepLSD/GlueStick/SuperPoint weights, source/config/env/logs сохранены
owner-local, ключевые SHA повторно проверены root. Glue checkpoint из native
cache добавлен verified supplement. Медленный SFTP адресно остановлен,
native HF/Xet скачал тот же pinned SHA без TLS bypass. Временные transport
parts/HF tool venv удалены после acceptance; архивы/weights/raw сохранены.
Единственная private карточка WORK/run.json и operations receipts актуальны.

## Приёмка, выдача и следующий шаг

[Общий отчёт](reports/2026-12-01/learned-room.md),
[PHOTO](reports/2026-12-01/learned-photo-lines.md),
[GEOMETRY/карта](reports/2026-12-01/learned-geometry-candidates.md),
[рецепт](../examples/learned-room/README.md),
[таблица](../examples/learned-room/comparison-metrics.csv).
Owner выдача `D:/Share/Room-learned-geometry-20261201` и ZIP собраны;
ZIP около208MB. Все ZIP entries и source files проверены по SHA;
точные identity/count/hash — в manifest и соседнем verification receipt.
Независимый verdict: **research scope PASS, geometry PARTIAL**,
включая отчёт/recipe/CAD3arms/сохранность/освобождение GPU.
Scoped checks: Python AST, UTF-8/JSON/локальные ссылки,255строк CSV,
`git diff --check`, неизменность frozen benchmark/consumer и точная JSON
паритетность всех45 legacy A/B/C строк после расширения finite union.
Capture-kit CI paths не затронуты. Временные helpers находятся вне Git;
принятые source/env/support/weights и worktree сохранены для review/replay.
Опубликован [PR #53](https://github.com/Kwentin3/photogrammetry-to-cad/pull/53)
поверх открытого #51, base/head проверены. Ссылка и результат добавлены
[в issue #52](https://github.com/Kwentin3/photogrammetry-to-cad/issues/52#issuecomment-7306904074).
Ветка опубликована, PR открыт для review; main/старые PR не менялись.
Source/locators/independent receipt и ZIP синхронизируются с окончательным
head этой ветки; проверенный точный head записывает manifest выдачи.
Обязательных научных/вычислительных шагов не осталось. Review/merge PR и
будущая метрическая продуктовая приёмка не объявляются выполненными.

Следующий вопрос отдельного исследования — native point assistance при тех
же cached lines/poses. Сокращение point context наблюдается, его причинная
роль не установлена. Это не разрешение новой аренды. Продуктовый следующий
шаг к размерам — контрольный размер и адресная досъёмка слабого стыка.
