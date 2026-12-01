# Goal #56: связная геометрия реального узла

**Статус: выполнен, поставка [PR57](https://github.com/Kwentin3/photogrammetry-to-cad/pull/57).**
Цель — открываемая и редактируемая связная CAD-геометрия
хотя бы одного заранее выбранного реального объекта/локального узла.
Завершённый опыт и валидный STEP неверной формы цель не закрывают.

Задание: [issue56](https://github.com/Kwentin3/photogrammetry-to-cad/issues/56).
Внешнее [ревью55](https://github.com/Kwentin3/photogrammetry-to-cad/pull/55#issuecomment-7314732354)
задаёт вопросы, а не установленную причину. Не объявлять всю съёмку негодной,
цвет причиной неудачи или методы исчерпанными без фактической проверки.

## База, полномочия, хранение

База — точный012ee37cda65a55cdb3efab3c8db13e5249fde82 из открытого PR55.
Ветка `goal/56-connected-cad`, отдельный source worktree; прежние PR/main
не мержить и не переписывать. Frozen outputs/inputs #50/#52/#54 сохраняются.
Private WORK — `D:/Share/Goal56-work` (ASCII для native mesh I/O).
Сохранённая выдача54 — `D:/Share/Spatial-reconstruction-20261201`;
полные native archives/checkpoints доступны по её retention.json.

Получен новый явный допуск владельца: **до$1 для Goal56**, один GPU-инстанс
не более2ч, диск80GB, включая трафик, сохранение и удаление. Подготовлен пакет
семи Point-SAM calls (archive SHA256
`3494308d05acc07a051307ac31dbbb3ff911ba176acb7e2b24dab37cedd85f46`).
Предел ставки с диском$.30/ч, трафик30GBin+5GBout по<=.005/GB, резерв$.20;
консервативный общий envelope$.975. До create повторно сверить native prices/
inventory; записать ID/time/deadline внеGPU доSSH. Stop110min/delete120min,
backup/SHA до удаления. Прежние$1/$2 и GPU63487999 относятся к закрытым задачам.
RAW, private locators, модели и ограниченные checkpoints не коммитить.

## Продуктовый кандидат и приёмка

До основной настройки выбран B — малое окно: лицевая стена native final
RGB-group77 и четыре видимые узкие поверхности20/23/32/88. Гипотеза продукта —
пять конечных граней с оконным проёмом и восемью общими рёбрами. Native labels
не являются истиной: каждую поверхность сначала проверить по исходному AV5M
облаку и фото; спорную семантику PVC/откоса оставить явной. Точные RGB, SHA,
радиусы association/fit и известные regression-фото зафиксированы в
`examples/connected-window/selection.json`. Скрытая толщина, стекло,
противоположная сторона и прямые углы не добавляются. Внешняя обрезка стены —
display crop, не физический край. Native raw/final геометрия уже заполняет окно;
это наблюдение не устанавливает единственную причину потери проёма.

Отдельный A выбран и зафиксирован до моделей: реальный макет DTU scan24,
серебристая малая надстройка с тремя видимыми гранями top/front/right.
Цель — их конечный контур и наблюдаемые общие рёбра; весь дом, нижняя и задняя
стороны не входят. Подготовлены49 кадров освещения3,49 камер и photogrammetric
Tola cloud825071точек. Private input-freeze SHA256:
`c6c6ffc24dcaad0573cd4e47005ec18af783bfb3dec0f7634555b1098666bc00`.
ROI35329 source IDs — выбор наблюдений, не сегментация; ручной контроль18034
точек/3полигонов — отдельный oracle. STL laser reference сохраняется отдельно,
не используется для labels/fit/нового ICP. Унаследованную калибровку в системе
STL отличать от независимости новой оценки. Права/источники и проявившийся
рельеф обшивки описывает `docs/reports/2026-12-01/object-data-56.md`.
Dice54 остаётся frozen сравнением.

Готовый результат должен иметь осмысленные конечные поверхности, общие
вершины/рёбра и открываемый CAD/STEP, согласованный с наблюдениями. Проём
обязателен для выбранного оконного узла. Границы display crop отличать от
физических границ. Ручные/агентные действия и каждый введённый constraint
учитывать; не выдавать ручной oracle за автоматическую цепочку.
Проверить native export/readback/topology и редактирование исходника;
показать несколько 3D ракурсов/наложения на фото, missing/unsupported
поверхности и конечные двусторонние отклонения. Масштаб и manufacturing
accuracy без независимых измерений не назначать.

Старые контрольные фото известны из54: это regression, не blind benchmark.
Новые настройки/semantic associations замораживаются до контрольной оценки;
точные критерии продукта фиксируются вместе с выбранной геометрией до tuning.

## Адресные вопросы и границы смыслов

1. Point-SAM: core/config/checkpoint/demo versions и фактическая семантика
   multimask при1/2+prompts, native iterative refinement. РасхождениеTrue
   в нашем адаптере и conditional в demo проверить парным опытом; не объявлять
   причиной без результата. Если проверяется RGB, XYZ/pool/prompts фиксированы.
2. Planar: начинать с final optimized→merge/project mesh и сохранённых групп,
   а не32raw rectangles. Проследить, какие границы/проём потеряны на какой
   стадии; пригодные merged regions довести до конечной связной геометрии.
3. Point2CAD: изучить и практически проверить подходящий native segmented
   input→surface/topology путь либо доказать конкретный blocker с разумной
   альтернативой. Отдельный ручной/oracle контроль допустим и явно обозначен.

Наблюдения/камеры → existing camera/projection и input manifests → selectors.
Native model predictions/segments → авторский API/source → existing analytic
fit/finite geometry owners. Подтверждённые поверхности/границы/связи → explicit
parameters → existing open-CAD consumer/OpenCascade → STEP.
Новая логика допустима только в подтверждённом пробеле; не создавать второй
владелец fitting/projection/transform или универсальный orchestrator.

## Распределение и текущая работа

Root: выбор продукта/полномочия, текущая запись, интеграция, приёмка/публикация.
Независимые содержательные части: native Point-SAM/Point2CAD; final Planar/
оконный узел до CAD; выбор/подготовка подходящего A. Каждый владелец отвечает
за цельный результат и исправления, не только обзор или один smoke-test.
Независимая wholeGoal acceptance подключается к готовой модели/доказательствам.

Обязательный объём (выполнен): проверка наблюдаемости выбранных поверхностей; native/API выяснения и
обоснованные actual опыты; связная геометрия/CAD с прямой проверкой; рецепт/
отчёт/ручной вклад; retention/cleanup; независимая продуктовая приёмка;
verified source push/stacked PR+issue link. При partial результат оставить
явным и не закрывать продуктовый Goal как достигнутый.

Point-SAM: точный старый core использует single-mask + raw-logit feedback после
начального prompt. Исправленный адаптер прошёл7 actual inference; локальные
contract tests отдельно не доказывают качество модели. Белый RGB
в54 одинаков при legacy-unit и native-centered, поэтому расхождение диапазона
не объясняет старый белый вход. CUDA inference выполнен в отдельном бюджете
выше; фактический quality verdict и неполнота масок приведены ниже.

Для native Point2CAD разрешён ограниченный CPU-опыт на существующем домашнем
Linux: точный авторский image, первоначально cache до35GiB, свободно минимум30GiB;
Первая попытка pull RuntimeMaxSec1200 остановлена адресно по раннему ETA,
terminal/daemon cancellation подтверждены; падение метода из этого не следует.
Для повторной доставки того же image на бесплатном хосте установлен разумный
RuntimeMaxSec3600, остальные пределы сохранены. Runtime не более900с,
1.5CPU/3GiB без extra swap, pids128 и max_parallel_surfaces1. Это существующий
бесплатный хост, не новая аренда; остальные контейнеры не затрагиваются.
Windows heavy-slot общий: чужие задания не отменять и ограничения не обходить.
При доставке полного12.91GB compressed image дисковый предел cache уточнён
до45GiB (guard40GiB), минимум свободных30GiB
сохранён. Это бесплатный существующий хост; CPU/RAM/runtime и денежный допуск
не расширялись. До завершения pull не запускать конкурентную загрузку image.

Следующий содержательный шаг находится вне этой поставки: определить нужный
узел собственной съёмки и требования к размерам/контрольному baseline, если
нужен измерительный CAD. Общий новый обзор стеков не является условием этого.

Текущее проверенное состояние: GPU63545635 **удалена**, полный native inventory[]
проверен17:35:19UTC,12.743min отcreate. Backup238files/10464852B, nativeSHA→local
readback и7NPZ readability PASS; archive SHA256
`1670ffc08649483ad122c831910bc4259373e9702eafdb061eb75728971e571a`.
Posted ledger$.042 на18:33:17UTC может запаздывать, conservative upper$.338875
с полным сетевым envelope/резервом<$1. Новую аренду остаток не разрешает.

A **manual-v3 model-stage PASS** независимого reviewer:3faces/3sharededges/
1shell/0solids, actualSTEP/edit/readback. STEP SHA256
`cfdc746b934789e35f7e0608121705281c5c3db8cdab8645ae92795e00ae3877`,
params `a8e032d352a75a6d35f811c7e6e7041a5b8d4c2cc5f30afdae649dee82848849`.
Четыре ошибочных исходных finite clicks исправлены по увеличенному training25,
без смены planes/GT fitting/90. Cold19 controls/2 exclusions frozen до чтения
reviewer CAD: perviewP95=6.444/8.427/4.975px,max9.614. Строгий8px gate и
area-weighted reverseMVS1.690>1.5 остаются непройденными; coarse-модель принята
по source границам/связям и независимой геометрии, не для изготовления.

Позднее initialv1/planes/ROI получен STL reference SHA256
`963f2893d40d72957acdeb0affcd8aaa888408b180f5a62b62af747554ba4665`;
source-corrections v2/v3 сделаны уже при availableSTL, но только по training
фото. Нет GT fitting/ICP/mainlabels, нет blind-validation claim. v3GT P95
top/front/right=.475/.279/.491scene,max=.886/.422/.730; MVS→GT P95=.500.
TopMVS reverse2.196 при GT.475 показывает пробелы наблюдений; весь прежний
ROI→CAD2.918/STLROI→CAD5.113 включает немоделируемый водосток/фон, не recall
трёх панелей. Frozen native artifacts находятся в examples/connected-cad/accepted.
Переносимый опубликованный selector/CLI replay дал EXACT те же vertices/faces/
frame/scale; raw иsemantic selectionSHA различаются явно для LF/CRLF.

B — PARTIAL: actual5-face/8-edge windowSTEP не принят, photoP95outer55.54/
inner69.61px и finiteunsupportedextensions остаются. Никакого диагноза всей
съёмки. Native source stage уже заполняет окно до CAD; причина не сведена к
единственному алгоритму или цвету. Улучшены3narrowsurfacefits, дальнейший
перебор остановлен после конкретного gate failure.

Point-SAM7 actual calls выполнены48с на pinnedGPU runtime с cachednativewheel:
mode/color pairs имеют те же XYZ/prompts/sourceIDs. Новый demo режим очищает
A plane supports, но маски top/right неполны, sharedfinitehullconnections0.
НаB исправленный режим не восстановил стену. Не выдавать API-fix за доказанную
причину старого провала. Native imagePoint2CAD на бесплатном хосте доставлен,
CPU/CGAL actualsmokePASS и author512 rehearsalPASS; main-demo512 завершён
native fit→clip→topology с2curves/0corners. Manual512 также завершён:
3curves/1exactunique corner, но однаcurve всего.262nativeunit/~.92px;
полный finite cap не принят ни у одного nativeoutput. Subsets различаются,
это не label-only ablation. Native normalization inverse сохраняет frame.
53CPU files/15934706Barchive SHA256
`11e37f6b2ed834c009940683223a5bd50bbdc033bd6dbdf3f98c9bdb9d6450c0`
прошли nativeSHA→localreadback.4контейнера удалены,8units/guardsPID0.
Exactauthorimage cache25372410692B сохранён намеренно для повторения,
free55573516288B; imageнеявляетсяrunningservice/оплачиваемойарендой.

Standalone3D viewer проверен native headlessChrome/softwareWebGL:8000source
points/6triangles, observationtoggle+camera-relayoutPASS и actualPNGосмотрен.
Mouse drag не автоматизировался. Первая вспомогательная проверка ошибочно
читала binary-packed rawPlotly arrays; проверка исправлена на нормализованные
_fullData, без изменения figure/model. Все её процессы завершены.
Owner-local пакет staged в D:/Share/Connected-CAD-20261201:526files/345638366B
до source snapshot, finalhandoff/README/manifest/ZIP. Полный Ainput+STL внутри,
не в Git. Primarymodel/source/controls/history явно различаются.

Весь content package/user outcome получил независимый PASS; read-only
приёмка — внешний sibling D:/Share/Connected-CAD-20261201.acceptance.md.
Source5651eaa1764ca111b3b0594d992750d44899fd98 опубликован/readbackremotePASS,
PR57 открыт к goal/54-spatial-reconstruction поверх открытого55. Это поставка
для ревью, merge не выполнялся. Финальный metadata head отражается в PR57 и
owner/source-revision.json; geometry/code bindings принятого результата сохраняются.

Owner пакет D:/Share/Connected-CAD-20261201.zip содержит полный Ainput/STL,
CAD/source/offline3D/контроли/сравнения/retention. Все854members исходной
content-версии прочитаны поSHA; final archive identity после publicationmetadata
хранится во внешней D:/Share/Connected-CAD-20261201.zip.json, без циклического
включения собственного ZIPhash в Git snapshot. Accepted STEP/parameters/control
bytes подтверждены в nativeGitarchive с core.autocrlf=false. Source AST16Python,
13JSON/10Markdown links/privacy PASS;5prompt contract testsPASS, actualGPU/CPU/
CAD/browser подтверждены отдельно. Whitespace source PASS; неизменённый native
STEP сохраняет13generated trailing spaces ради actual artifact SHA.
Capture-kit CI paths не затронуты, запуск unrelatedCI не требуется.

Два собственных временных browser profiles/DOM-копии удалены после terminal
и проверки границ путей; screenshots/JSON evidence сохранены. Native GPU/CPU
ресурсы закрыты, valuable caches/parent assets явно retained. Незакрытых
обязательных содержательных пунктов нет. CoarseA принят; B и автоматические
finite outputs остаются PARTIAL в явных границах отчётов.
