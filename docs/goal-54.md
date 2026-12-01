# Goal #54: пространственная реконструкция на реальном предмете и комнате

**Текущий статус:** четыре направления реально выполнены; геометрия **PARTIAL**.
GPU удалена после полного backup; заканчиваются независимая приёмка,
единая упаковка и публикация. До этих шагов весь Goal не завершён.

Задание — [issue #54](https://github.com/Kwentin3/photogrammetry-to-cad/issues/54).
[Единый результат](reports/2026-12-01/spatial-reconstruction.md),
[рецепт](../examples/spatial-reconstruction/README.md),
[обновлённый реестр](reports/2026-12-01/learned-geometry-candidates.md).
Старая пошаговая история сохранена как superseded evidence вне Git; текущая
запись задачи только эта.

## Границы и принятые решения

Цель — проверить четыре различных способа получения пространственной
инженерной геометрии: каркас из облака; cloud segmentation → поверхности/
топология; реально исполненная CAD-программа; структурные поверхности по фото.
Набор несвязанных примитивов не выдаётся за готовую модель объекта.

База ветки `goal/54-spatial-reconstruction` —
`bf803bfd627a38a7aa8be4329c1b33756e0e8b91` из открытого PR #53.
Статус #53 повторно проверен, head неизменён. Stacked base —
`goal/52-learned-geometry`; прежние PR не мержить.
Frozen #50/#52, их входы и параметры не меняются. Новый SfM/dense комнаты,
переобучение, ядра Meshroom/AV/OpenCascade и миграция в Hermes не входят.

Владелец отдельно разрешил **до $2 за весь Goal**, один GPU-инстанс до4часов,
включая диск, трафик и резерв сохранения/удаления. Бюджет #52 не переносится.
Новые платные ресурсы и превышение этого предела не разрешены.

## Зафиксированные данные

Выбор сделан до предсказаний:
[benchmark.json](../examples/spatial-reconstruction/benchmark.json), SHA256
`c5c88049f5ebcb109390c3b341cc2e5933356f0d3cb9f1de84f5e8caa06e1d0b`.

| Набор | Вход и split | Что не известно |
|---|---|---|
| A: Dice20 | 20 реальных фото alansartlog/CC BY4.0, прежние AV-камеры и47037points. Train38230/reserved8807; контрольные фото04/09/14/19. | Независимого CAD/размеров нет; не идеальный куб/6planes/90°. Абсолютное пересечение с обучением неизвестно. |
| B: комната | Прежние77JPEG, fixed AV/COLMAP и AV5M2115097points. Broad raw crop85405, train64321/reserved21084. Новые photo priors только8trainviews. | Масштаб unknown; crop включает фон/предметы, не GT primitive labels. |

Все фото участвовали upstream SfM/dense; новые reserved points — проверка
согласия с наблюдениями, не независимая метрическая истина. Исходный RGB
обоих облаков uniform white, не потерян адаптером. Cloud models получают
только train. Frozen controls не используются для подбора prompts/формы.

NerVE bbox normalization, Point-SAM mean/max-radius и native CAD bbox/FPS
разделены по официальным API, с точными inverse/source IDs.
Для Planar A единственный заранее разрешённый Sim3 — extent0.5, identity
rotation, fixed center; [frame](../examples/spatial-reconstruction/planarsplat-A-frame.json)
SHA `476011933c4a62538ac6325cd86ea465d79ca43fe625fc11f22073f72402c900`.
Это перевод nominal units для native TSDF depth cutoff5, не physical scale.
Локального совмещения, ICP, принудительных90° и скрытых толщин нет.

## Фактически проверено

| Направление | A | B |
|---|---|---|
| [NerVE](reports/2026-12-01/cloud-wireframe.md) | Raw632vertices/335edges/298components; native curves не завершены. | Raw967/565/439components;0/5 надёжных target associations, finite pooled=null/missing14/unevaluable1. |
| [Point-SAM → finite surfaces](reports/2026-12-01/cloud-surfaces-cad.md) |6near-duplicateFace,1approxplane group; reserved support18.13%/reverse93.82%. |2Face/0Solid, support5.86%/reverse17.59%, нет конечного стыка/проёма. |
| Native Open3D multi-patch control |9Face/0Solid,38.12%/94.26%; больше опоры, крупные пропуски. |12Face/0Solid,6.22%/21.96%; отдельные patches. |
| CAD-Recode → actual exact-author CQ | seed0invalid, seeds1/2valid; выбранseed2,44Face119Edge1Solid/STEP roundtrip.38.36%/30.97%, форма ненадёжна. | Все3invalid; selected=null, INVALID diagnostics сохранены. |
| [PlanarSplatting](reports/2026-12-01/structural-room.md) |5000steps+merge,333rawrectangles→53instances→64733finaltriangles; support0.56%, inverse exact. |2024rawrectangles→prune2013→99instances→379820triangles; support16.14%,29openCADFace/0Solid/0hole/0sharededges. |

Support radii A0.001857064/B0.012 — настройки observational consistency,
не производственный допуск. Обратная оценка Planar ограничена общей областью:
A99.195%/B62.695% площади вне неё, отдельно не оценены, не объявлены false.
A photo CAD selection по frozen center-in-bbox rule пуста, правило не меняли.
B из32 заранее выбранных raw primitives3 отклонены planar guard без ремонта.

Старые fixed STEP #50/#52 оценены на той же B ROI: support12.48%/12.55%,
reverse36.24%/35.35%. Это не повтор fit. Их входы могли включать новый holdout,
а конечные контуры/проём имеют ручной вклад; out-of-sample сравнение не заявлено.

Actual CAD context проверен before/native/after:256source-traced XYZ,
native FPS-order, decoder257positions, равенство256embeddings native encoder,
EOS/no truncation, без system/history/tools. Два дополнительных seed1/2 —
permutations того же8192raw pool, не paper best-of10/new data. Выбор только
valid+STEP roundtrip и train-only author Chamfer; GT/holdout/repair не применены.

Новый подтверждённый consumer gap несвязанных Faces исправлен узко:
native `Face.sew_faces` groups → existing Shell/Compound после прежнего
первого `Shell(faces)` пути. Disjoint fixture и реальные6/9/12/29Face output
прошли native STEP/readback; connected first path и schema прежние.
Ядра build123d/OpenCascade не патчились.

## Выполнение и сохранение

Одна RTX3090/100GB, instance **63487999**, start **2026-12-01 10:47:19UTC**,
compute+disk$0.241111/h. Консервативный полный4h envelope$1.37955<$2.
Watchdog stop14:32:19UTC; обязательный destroy **до14:47:19UTC**
(**17:47:19МСК**). Все GPU actual завершены, cleanup подтверждён.
B priors21s + native cached resume2m28s; полный A CLI148s с priors.

Runtime/package gaps локализованы и сохранены: NerVE native toolchain/sysroot,
CAD pip24.3.1, Planar fresh-conda MKL/SAT → native clone accepted base,
typing_extensions4.16/pyglet1.5.27/addict2.4/libusb/Open3D0.18.
Никаких model/kernel patches. Planar cache сохранён и повторно не считался.
Ложное ожидание `__file__` namespace quaternion исправлено на compiled `_C`;
operator Python exit-code gate исправлен, actual runtime paths проверены.

Постоянная curated выдача — `D:/Share/Spatial-reconstruction-20261201`.
Cloud subtree READY:178files18.96MB,21PNG, selected CQ source/STEP и все failures.
Planar full native A/B locally readable; priors/raw/export inputs доступны.
Все3largecheckpoints5.98GB уже fully retained/fullSHAverified внеGPU.

Оператор `gpu_operations` — единственный владелец WORK/run.json, аренды,
полного backup и destroy. Final native snapshot:4954files,2.763GBuncompressed,
tar2.360GB, SHA prefix3418089c…424972; full local readback4954files PASS.
Исключён только12GB дублирующий NerVE conda download cache/repodata/failed
sysroot; acceptedpins, legacyTorchwheel1.838GB и actual compiled extensions
сохранены. Подробные locators/полныеSHA — вне Git.

ROOT conditional RELEASE выполнен после полного native→local SHA PASS и
structural RETENTIONREADABLE A/B:63487999 удалён13:23:03.446899UTC,
native inventory `--all` подтверждает отсутствие. Новых платных ресурсов нет.
Posted ledger13:28:36=$0.633, billing может запаздывать; conservative actual
walltime+трафик+reserve=$1.042<$2. Provider meter17.8GBin/10.5GBout:
плановые10GBout превышенына0.5GB, причина расхождения с payload unknown.
Денежный лимит не превышен и бюджет не расширялся. Это явно записано в отчёте.

Home CPU task containers0, временные данные выгружены/удалены адресно.
Два проверенных runtime image с общими слоями1.362GB намеренно сохранены
для воспроизводимости в лимите2GB. Соседние сервисы не менялись.

## Оставшиеся обязательные шаги

1. Завершить независимую wholeGoal приёмку (владелец acceptance), устранить
   конкретные пробелы без новых исследовательских веток.
2. Единый private package/source/retention manifest/ZIP с SHA readback.
3. Финальные AST/UTF8/JSON/links/diff checks и raw frozen byte parity.
   Текущие checks PASS:20Python/2JSON/11Markdown; frozen7rawfiles unchanged.
   Capture-kit CI paths не затронуты.
4. Verified commit/push, stacked PR от актуальной разрешённой базы #53,
   ссылка из issue54. Старые PR не мержить.
5. После всех пунктов обновить этот статус и закрыть Goal. Geometry PARTIAL
   и unknown scale сохраняются независимо от готовности исследования.

Следующий шаг: root интегрирует готовую выдачу и отзыв acceptance,
упаковывает и публикует результат. Окончательный стек остаётся на рассмотрение
владельца, текущие данные не доказывают готовность модели для изготовления.
