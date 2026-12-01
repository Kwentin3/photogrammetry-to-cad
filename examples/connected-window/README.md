# Конечный узел малого окна

Это рецепт конкретного опыта Goal56, а не автоматический распознаватель окон.
[Отчёт](../../docs/reports/2026-12-01/connected-window-56.md) задаёт фактически
проверенный предел. Actual5face STEP выполнен, но **форма PARTIAL**, finite/photo
ошибки остаются. Этот рецепт не объявляет готовую автоматическую реконструкцию.

Входы: сохранённый final B PlanarSplatting, исходный AV5M ASCII PLY, frozen AV
scene и оригинальные фотографии. Они частные и в Git не входят. SHA/группы/
пороги/контроли находятся в [selection.json](selection.json). Нужна существующая
Python-среда с Open3D, numpy, scipy, Pillow, matplotlib и build123d/OCP;
новый ML runtime и GPU для этого CPU-потребителя не нужны.

Запускать от корня репозитория обычным Python. Каждый output должен быть новым.
Для работы агента на Windows команды дополнительно исполняются через общий
managed executor с владельцем, TTL и действующими лимитами; это не часть
предметного формата модели.

Точный повтор выданного CAD использует сохранённые явные параметры и не запускает
RANSAC повторно:

```powershell
python <retained-final-CAD>/model.py <retained-final-CAD>/parameters.json <WORK>/rebuild
```

Путь эксперимента от исходных наблюдений приведён ниже. Новый RANSAC fit — новый
кандидат: для точного SVD replay нужны сохранённые support IDs, одного seed
недостаточно. Actual support и их SHA находятся в частном `handoff.json`.

```powershell
python scripts/connected_window.py fit-support --mesh <saved-final-B.ply> --cloud <AV5M-raw.ply> --scene <AV-scene.json> --selection examples/connected-window/selection.json --surface-rois examples/connected-window/training-surface-rois.json --out <WORK>/narrow-support
python scripts/connected_window.py accepted-wall --support <WORK>/narrow-support --accepted <retained-Goal50-A-depth> --contract examples/connected-window/accepted-wall-contract.json --out <WORK>/final-support
python scripts/connected_window.py assemble --support <WORK>/final-support/support.json --scene <AV-scene.json> --selection examples/connected-window/selection.json --extent examples/connected-window/finite-extent.json --images <originals> --out <WORK>/final-probe
python scripts/connected_window_views.py --step <WORK>/final-probe/CAD/model.step --parameters <WORK>/final-probe/parameters.json --support <WORK>/final-support --cloud <AV5M-raw.ply> --scene <AV-scene.json> --selection examples/connected-window/selection.json --images <originals> --out <WORK>/evidence
python scripts/assess_analytic_patch.py --scene <AV-scene.json> --photos <originals> --holdout examples/connected-window/outer-control.json --candidate REF=<WORK>/final-probe/geometry.json --out <WORK>/outer-control
python scripts/assess_analytic_patch.py --scene <AV-scene.json> --photos <originals> --holdout examples/connected-window/inner-control.json --candidate REF=<WORK>/final-probe/inner-geometry.json --out <WORK>/inner-control
```

`fit-support` переносит только native membership и сохраняет source vertex IDs
и raw point IDs. Plane fitting принадлежит существующему `fit_plane`.
Пространственный holdout выделяется до RANSAC. Источник и selection проверяются
по SHA; nearest-neighbour поиск ограничен радиусом0.06 с самого начала.
Дополнительные white-strip ROIs явно ручные. Только sill использует объединение
точек, видимых хотя бы в одной из двух ROI, по сохранённой диагностике depth masks;
остальные selectors пересекаются. Новые точки не добавляются.
Если для поверхности нет опоры, она остаётся missing; raw-сборка останавливается.

`accepted-wall` выполняет один согласованный probe уже существующим fitted wall:
проверяет закреплённые report/indices SHA и идентичность cloud/scene, переносит
только wallplane и исходные point IDs. Старые hole и вторая стена не читаются.
Контроль native planes воспроизводится командой `assemble --native-planes`
с теми же другими аргументами; это отдельный, геометрически не принятый control.

`assemble` пересекает пять уже полученных плоскостей. Четыре ручных клика из
[finite-extent.json](finite-extent.json) задают только конечное положение
на попарных стыках narrow surfaces. Клики связаны с SHA оригинальной фотографии.
Не вводятся90°, равные глубины или общая задняя плоскость. Внутренний проём
образуют вычисленные стыки, а внешний периметр стены — явно неизмеренный crop.

`CAD/model.py` и `CAD/parameters.json` — самостоятельный редактируемый источник
существующего OpenCascade consumer. Изменение этих явных параметров и повторный
запуск `python model.py parameters.json <new-output>` проверяются отдельно.
Не выдавать изменённый вручную параметр за новое наблюдение.

`connected_window_views` читает именно STEP, сохраняет native tessellation,
три ракурса и конечные двусторонние отклонения. Forward опора обусловлена selectors,
поэтому это не полная оценка recall комнаты. В source→CAD входят holdout points,
включая RANSAC rejects; wall ограничен только display crop, points над отверстием
не исключаются. В обратном направлении отдельно используются все ассоциированные
points и **весь AV5M**: узкие ручные ROI не подменяют полную обратную опору.
Геометрическая приёмка также требует проверки
фото, false links, missing surfaces и истинного смысла границ.

Старые контрольные фотографии известны: полученные метрики являются regression.
Новый бюджет, training/SfM/dense, физический масштаб и пригодность для изготовления
этим рецептом не предоставляются.
