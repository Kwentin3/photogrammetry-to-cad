# Подготовка DTU24 для связного CAD

## Открыть или изменить принятую модель

[Готовый STEP](accepted/model.step) — три связанные открытые макропанели
серебристого узла. [Параметры](accepted/parameters.json) и [native inspection](accepted/inspection.json)
сохраняют точный принятый артефакт. Физическая точность не аттестована.
Чтобы пересобрать или отредактировать CAD, не нужны фото, GPU или ML-модели:

```console
python scripts/build_open_patch.py examples/connected-cad/accepted/parameters.json /private/work/new-cad
```

Изменяйте копию `parameters.json`; новый каталог получает STEP, standalone
`model.py` и проверку native export/readback. Семь вершин, три конечные грани
и общие рёбра заданы явно. [Полный отчёт](../../docs/reports/2026-12-01/connected-dormer-56.md)
показывает ручной вклад, точность сопоставления, ограничения и историю поправок.
Для точных SHA frozen артефактов используйте `git clone --config core.autocrlf=false`;
в каталоге `accepted/` сохранены фактические bytes принятого native результата.

## Получить исходные наблюдения

Из корня репозитория можно получить тот же реальный вход A: 49 фото DTU scan24
с освещением3, 49 исходных камер и Tola MVS cloud, затем выделить заранее
выбранный наблюдаемый участок серебристой обшивки слухового выступа.
Только три видимые поверхности top/front/right; скрытое замыкание не задано.
Подготовка не выполняет сегментацию, fitting, CAD или вызовы моделей.

## Окружение и запуск

Нужен Python с `numpy`, `Pillow`, `matplotlib`, `fsspec[http]`.
Проверено на Python3.11.9, numpy2.2.6, Pillow12.3.0, matplotlib3.10.7,
fsspec2025.9.0 и aiohttp3.13.2. Существующее совместимое окружение можно
использовать напрямую; отдельный установщик не нужен.

```console
python scripts/prepare_dtu_dormer.py --help
python scripts/prepare_dtu_dormer.py --out /private/work/dtu24
python scripts/prepare_dtu_dormer.py --out /private/work/dtu24 --verify-only
```

`--out` — каталог данных **вне Git**; Windows-путь также принимается.
`--verify-only` читает существующие100 payload-файлов и пересчитывает камеры,
ROI, source IDs и projections в памяти. Сеть и запись файлов отключены.
Без этого флага скачиваются только отсутствующие члены официальных ZIP;
существующий файл с неправильным SHA/CRC вызывает ошибку и сохраняется.
Повтор после прерывания использует уже проверяемые полные файлы; `.dtu24-part`
принадлежит только этому рецепту и не является готовым payload.

Перед загрузкой обеспечить до1GiB свободного места для данного каталога,
до2GiB памяти процесса и ограничение времени180с. На Windows запускать через
общий managed executor по действующему AGENTS.md, owner `heavy:data56-prepare`,
TTL180; на Linux можно использовать штатный `timeout 180s` перед командой.
Остановка — отмена конкретного RunId/процесса; до повтора проверить его
завершение. `--max-seconds`, `--max-payload-mib`, `--max-disk-mib` разрешают
только уменьшить пределы180с/250MiB выбранного payload/1000MiB каталога.
Payload cap не является обещанием точного wire traffic: ZIP index/range blocks
добавляют накладные данные. Одновременно работает не больше4 workers.

Это один предметный рецепт: установленный fsspec HTTPFile и стандартный
zipfile читают только выбранные archive members; CRC и SHA сверяются с
[точным manifest](object-benchmark.json). Полные ZIP129.6GB/47.2GB
не скачиваются. Официальный `ReadMe.txt` также сохраняется с исходными байтами.

## Что появится в `--out`

| Путь | Содержимое и роль |
| --- | --- |
| `inputs/photos/` | 49 оригинальных rectified PNG, light3, 1600×1200 |
| `inputs/calibration/` | 49 native3×4P и официальный ReadMe |
| `inputs/photogrammetry/tola024_l3.ply` | Исходные825071 XYZ/normals/diffuseRGB в native порядке; не reference |
| `inputs/cameras.json` | Те же P и размеры кадров, без новой калибровки/transform |
| `inputs/target-dormer/selection.json` | Заранее выбранный шестиугольный observation ROI на фото25 |
| `inputs/target-dormer/projection-roi-source-ids.npy` | 35329 нулевых индексов вершин исходного PLY |
| `inputs/target-dormer/projection-roi-observations.npz` | `source_ids`, `xyz`, `rgb`, `normal` соответствующих вершин |
| `inputs/target-dormer/projection.npz` | Те же `source_ids`, original-resolution `pixels25[N,2]`, `depths25[N]` |
| `verification/` | Contact sheet49, cloud overlays1/25/49 и контур ROI |
| `acquisition-receipt.json`, `input-freeze.json` | Точные **исторические** записи принятого baseline; metadata CRLF фиксирован явно |
| `preparation-receipt.json` | Отдельный результат текущего запуска и ссылка на baseline identity |

Исторические записи воспроизводятся как records принятого входа, а не как
утверждение, что в новом каталоге ещё не было GT или моделей. Время текущего
запуска находится только в `preparation-receipt.json`. `--verify-only`
ничего не перезаписывает и сообщает результат в stdout.

Основной cloud SHA256:
`8f06a1add245c140facfa162afeee5f01274a29ba70e910a077c3134c4b4a8a0`.
Исходный `input-freeze.json` SHA256:
`c6c6ffc24dcaad0573cd4e47005ec18af783bfb3dec0f7634555b1098666bc00`.
Скрипт проверяет bytes/CRC/SHA всех100 исходных файлов, camera JSON SHA,
native vertex order/source IDs и соответствие существующих NPZ массивов.
Проекции вычисляет существующий `visible_patch_camera.projection_camera/project`.

Фактические native RGB всего Tola cloud и ROI постоянны `[255,255,255]`.
Наличие RGB полей не означает сохранённый цвет объекта и само по себе не
объясняет результат алгоритма. Отдельная photo25 RGB-вариация — иной явно
помеченный опыт на тех же XYZ/source IDs; этот рецепт её не подменяет.

## Границы и независимый reference

ROI — одна агентная область наблюдения, **не surface labels** и не готовая
CAD-граница. В него могут попадать скрытая крыша, водосток и рельеф черепицы.
Прямые углы и равенство длин не назначены. Native координаты сохраняются;
номинальные CAD units не устанавливают физический масштаб или точность.

Материал авторов — citeware: указывать Jensen et al., *Large Scale Multi-view
Stereopsis Evaluation*, CVPR2014. Raw/GT не публикуются в Git; training overlap
неизвестен. [Отчёт и первичные источники](../../docs/reports/2026-12-01/object-data-56.md).

Structured-light `reference/stl024_total.ply` — отдельный поздний evaluation
input, SHA `963f2893d40d72957acdeb0affcd8aaa888408b180f5a62b62af747554ba4665`.
Данный CLI его не скачивает и не читает. GT не применяется для основных
surface labels, новой регистрации/ICP или подгонки предметной геометрии.

## Наблюдения → агентные опоры → конечный CAD

Geometry stage проверен в существующем Python3.11 окружении: numpy2.4.6,
scipy1.17.1, Open3D0.20.0, build123d0.13.0/OCP8.0.1.1, Pillow12.2.0,
Plotly7.1.0. Для PNG использован отдельный overlay matplotlib3.10.8 с прежними
preview pins; основной ML/geometry venv не менялся. Версии data-preparation
окружения выше отличаются; это два фактически проверенных этапа.

Следующие команды выполняются из корня проекта в geometry environment,
с новыми пустыми output-каталогами. На Windows они входят внутрь managed
команды с owner/TTL по AGENTS.md. PowerShell-переменные обозначают частные
каталоги пользователя; Linux-аргументы те же.

```powershell
$DataRoot = 'D:/Share/DTU24'
$CadRoot = 'D:/Share/DTU24-CAD'
python scripts/point2cad_prepare_manual.py --observations "$DataRoot/inputs/target-dormer/projection-roi-observations.npz" --projection "$DataRoot/inputs/target-dormer/projection.npz" --selection examples/connected-cad/manual-surfaces.json --fit-threshold .75 --out "$CadRoot/manual"
python scripts/connected_dormer.py assemble --inputs "$DataRoot/inputs" --planes "$CadRoot/manual" --selection examples/connected-cad/dormer-selection.json --out "$CadRoot/model"
python scripts/connected_dormer.py inspect --inputs "$DataRoot/inputs" --model "$CadRoot/model" --selection examples/connected-cad/dormer-selection.json --out "$CadRoot/views"
python scripts/dormer_controls.py --inputs "$DataRoot/inputs" --model "$CadRoot/model" --controls examples/connected-cad/observed-controls.json --out "$CadRoot/controls"
```

Первый шаг создаёт **ручной контроль** по трём заранее выбранным inset ROI,
source IDs и прежним `fit_plane`; он не вызывает Point-SAM/Point2CAD и не
подменяет автоматическую сегментацию. `manual-surfaces.json` — явный источник
этих ROI. Raw SHA и semantic JSON SHA сохраняются раздельно, поэтому разные
LF/CRLF в опубликованном selector не меняют принятый смысл разметки.

`dormer-selection.json` содержит конечные source-пиксели и смежность. Старые
неудачные control marks остаются только в `historical_control_vertices`;
текущие независимые19 отметок/2 исключения берутся из `observed-controls.json`
и проверяются отдельной последней командой. Не используйте старые отметки
как актуальную истину. Frozen `accepted/selection.json` сохраняет точный
исторический вход принятого артефакта, включая прежние diagnostic controls.

Actual replay опубликованных selector/CLI на сохранённых наблюдениях дал
**точно те же vertices/faces/frame/scale** и успешный native STEP readback.
Metadata и новый timestamp STEP могут иметь другие SHA; это не повод
перезаписывать frozen `accepted/`. Для его точных байтов берите готовый файл.
