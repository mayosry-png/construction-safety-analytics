# Construction injury and illness analytics

**What 18,701 recordable cases reported by 3,659 US construction establishments say about where
harm concentrates, and what the data cannot tell you about why.**

Interactive dashboard: **https://mayosry-png.github.io/construction-safety-analytics/**
Notebook with all outputs: [`notebooks/01_hse_analysis.ipynb`](notebooks/01_hse_analysis.ipynb)

---

## The short version

Two calendar years of OSHA's establishment-level case detail data, filtered to construction
(NAICS sector 23), give 18,701 recordable cases, 23 deaths, 6,203 cases with days away from work
and about 2.05 billion hours of reported exposure (roughly 1.03 million full-time-equivalent
years).

Four findings hold up under scrutiny:

1. **Frequency and severity point at different exposures.** Contact with objects and equipment is
   46.2% of cases but only 28.4% of lost days. Falls, slips and trips are 21.2% of cases, 34.3% of
   lost days, and 9 of the 23 deaths. A programme that chases report counts will chase the wrong
   exposure.
2. **The trades that generate volume are not the trades with the worst rate.** Poured concrete
   (3,904 cases) and roofing (2,742) dominate the count. Per 200,000 hours worked inside this
   population, framing (6.90), highway/street/bridge (4.07) and other foundation work (3.71) sit
   far above the sector's 1.82, while structural steel and precast concrete (0.70) sits well below
   it despite 1,270 cases.
3. **The single most actionable operational pattern is work at height.** Cases where the narrative
   describes climbing or working from a ladder, scaffold or roof are 13.2% of cases, 17.6% of lost
   days, 6 of 23 deaths, and the highest share of cases that lose time (42.3%, median 21 days).
4. **"Risk concentrates in a few bad sites" is not what the data says.** The top 10% of
   establishments by case count hold 44.9% of cases but also 29.7% of reported hours. Of the 72
   establishments large enough to judge, only 6 report at least 1.5 times the volume their hours
   predict. Concentration is real, and mostly it is size.

Everything below is computed by the scripts in this repository. No figure is typed by hand.

---

## Data

**Source.** US Department of Labor, OSHA, *Establishment Specific Injury and Illness Data (Injury
Tracking Application)*, <https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data>

| File | Period | Size | What it is |
|---|---|---|---|
| `ITA_Case_Detail_Data_2023_through_12-31-2023OIICS.zip` | CY2023 | 125 MB | one row per recordable case (Forms 300/301), OIICS-coded |
| `ITA_Case_Detail_Data_2024_through_12-31-2025.zip` | CY2024 | 83 MB | same, filed through 2025 |
| `case_detail_data_dictionary.pdf` | — | 188 KB | field definitions (Dec 2025 version) |
| `ITA_data_users_guide.pdf` | — | 332 KB | collection rules, coding notes, caveats |
| `2022_NAICS_Structure.xlsx` (US Census Bureau) | — | 88 KB | official trade names for the NAICS 6-digit codes |

Field-level definitions, the OIICS autocoding method and the NIOCCS occupation coding are
documented in the data dictionary; the numbers in this project follow those definitions.

**What the dataset covers.** Establishments with 100 or more employees in the industries listed in
Appendix B to 29 CFR 1904 Subpart E must submit case-level detail from the OSHA Form 300 log and
Form 301 incident report. The CY2023 file also contains many submissions from establishments in the
20-99 employee band, which the requirement does not cover; the CY2024 file does not. That single
fact drives most of the caveats in this project.

**Coverage, in numbers.** The filtered construction subset is 18,701 cases from 4,252
establishment-years: 11,360 cases from 2,744 establishments in CY2023 and 7,341 from 1,508 in CY2024.
That is 1.3% and 1.1% respectively of all cases in the ITA files. Construction is not 1% of US
injuries; it is 1% of the *large-establishment* population that files case detail.

**Not downloaded, deliberately.** The 300A summary files (87 MB each) are not part of the pipeline:
hours worked, headcount and establishment size are already carried on every case-detail row, so the
summary files add nothing for this analysis.

---

## Method

```
data/construction_cases_2023_2024.csv.gz    18,701 construction cases, 35 columns
   │
   ├── analysis/build_dataset.py    stream both OSHA CSVs, keep NAICS 23*, write the subset
   ├── analysis/activity_rules.py   the ordered keyword rules for "what was the worker doing"
   ├── analysis/analyze.py          all aggregates → data/derived/*.csv + dashboard payload
   ├── analysis/make_dashboard.py   payload + template → index.html
   └── analysis/build_notebook.py   build and execute the notebook
```

Decisions worth stating:

- **Hours are de-duplicated.** `total_hours_worked` and `annual_average_employees` are
  establishment-level fields repeated on every case row; summing them across rows would inflate
  exposure by the case count. The pipeline de-duplicates on `(establishment_id, year)` first.
- **Rates use OSHA's 200,000-hour base** (100 full-time workers for a year), and they describe this
  reporting population only. OSHA states the ITA data are not representative of all establishments
  in an industry and should not be used to calculate industry incidence rates; the rates here are
  internal comparisons, labelled as such everywhere.
- **Exposure, nature and body part are grouped by the first digit of the OIICS code**, not by title
  string. The two export vintages carry different titles for the same code (`Fall to lower level`
  in CY2023, `Falls to lower level` in CY2024), so the code is the stable key. OSHA assigns these
  codes with the BLS OIICS autocoder, at two digits only.
- **Occupation** comes from NIOSH's NIOCCS model reading the free-text job title; 10.5% of cases
  come back uncoded and are excluded from occupation rankings, not silently assigned.
- **Days away and restricted days are kept separate.** `days_lost` is their sum and is labelled
  "days away or restricted" wherever it appears; the two are never merged silently.
- **The activity buckets are a screening device.** Ten ordered, first-match-wins keyword rules over
  the employer's narrative. They match 68.9% of cases. A different rule set would move cases
  between buckets; the notebook states this and shows the rules in full.
- **Year comparison uses a matched panel.** Only the 593 establishments that filed in both years are
  compared, because the reporting population changed between them.

---

## Findings

### 1. Severity: 37% of lost-time cases keep the worker out for more than a month

| Outcome | Cases | Share |
|---|---:|---:|
| Death | 23 | 0.1% |
| Days away from work | 6,203 | 33.2% |
| Job transfer or restriction | 5,753 | 30.8% |
| Other recordable case | 6,722 | 35.9% |

One case in three (33.3%) involves days away from work or a death. 267,858 days away and 285,717
restricted-duty days. Median 15 days away per lost-time case, 90th percentile 139 days, maximum 526. The distribution is bimodal: a cluster of one-to-five-day
absences, then a second cluster past 90 days that carries most of the cost.

### 2. Frequency is not severity

| Exposure group | Cases | Share of cases | Share of lost days | Median days away | Deaths |
|---|---:|---:|---:|---:|---:|
| Contact with objects and equipment | 8,648 | 46.2% | 28.4% | 9 | 3 |
| Falls, slips, and trips | 3,956 | 21.2% | 34.3% | 31 | 9 |
| Overexertion and bodily reaction | 3,893 | 20.8% | 28.5% | 17 | 0 |
| Exposure to substances / environment | 733 | 3.9% | 1.1% | 4 | 1 |
| Transportation and pedestrian | 654 | 3.5% | 3.8% | 12.5 | 7 |
| Not coded | 632 | 3.4% | 3.4% | 17 | 3 |
| Violence, animals, person-related | 146 | 0.8% | 0.3% | 4 | 0 |
| Fires and explosions | 39 | 0.2% | 0.3% | 24 | 0 |

The severity index (share of lost days ÷ share of cases) is 1.62 for falls, 1.37 for overexertion
and 0.61 for contact with objects. Two cells carry the worst of it: falls to a lower level (964
cases, 50.3% lose time, median 33 days) and slip, trip or fall on the same level (1,894 cases, 47.6%
lose time, median 32.5 days, 6 deaths). The second is the one a toolbox talk is most likely to
dismiss as trivial.

### 3. Which trades

| Trade (NAICS) | Cases | Deaths | Share losing time | Median days away | Cases per 200k hours |
|---|---:|---:|---:|---:|---:|
| Poured concrete foundation and structure (238110) | 3,904 | 4 | 32.9% | 16 | 1.99 |
| Roofing (238160) | 2,742 | 3 | 37.7% | 15 | 1.91 |
| Highway, street, and bridge (237310) | 1,782 | 4 | 35.1% | 24 | 4.07 |
| Framing (238130) | 1,615 | 2 | 34.5% | 15 | 6.90 |
| Structural steel and precast concrete (238120) | 1,270 | 1 | 33.8% | 21 | 0.70 |
| Masonry (238140) | 1,246 | 2 | 38.3% | 20 | 1.34 |
| Plumbing, heating, air-conditioning (238220) | 1,205 | 0 | 29.5% | 9 | 1.05 |
| Electrical and other wiring (238210) | 709 | 0 | 27.5% | 10 | 1.72 |

By occupation rather than employer: construction labourers (2,804 cases), carpenters (2,442),
roofers (1,852), first-line supervisors (1,553). The longest absences sit with structural iron and
steel workers (median 26.5 days), brickmasons (23.5) and supervisors (19) — small groups where the
severity, not the count, is the reason to look.

### 4. Operations: what people were doing

| Activity bucket | Cases | Share | Share of lost days | Share losing time | Median days | Deaths |
|---|---:|---:|---:|---:|---:|---:|
| Handling, lifting, carrying materials | 2,730 | 14.6% | 15.0% | 32.7% | 17 | 2 |
| Climbing / ladder, scaffold, roof | 2,469 | 13.2% | 17.6% | 42.3% | 21 | 6 |
| Installing, erecting, dismantling | 1,532 | 8.2% | 7.1% | 29.2% | 10.5 | 0 |
| Driving, hauling, traffic | 1,482 | 7.9% | 8.3% | 36.8% | 14 | 5 |
| Walking, standing, moving | 1,415 | 7.6% | 8.9% | 34.7% | 19 | 0 |
| Powered tools and equipment | 1,381 | 7.4% | 6.5% | 29.6% | 13 | 1 |
| Working at height or elevated | 560 | 3.0% | 3.2% | 31.6% | 21 | 1 |
| Finishing, coating, cleaning | 568 | 3.0% | 2.8% | 29.4% | 15 | 1 |
| Trenching, excavation, groundworks | 399 | 2.1% | 2.0% | 39.1% | 16 | 2 |
| Demolition or removal | 356 | 1.9% | 1.8% | 31.2% | 10.5 | 0 |
| Not described by the rules | 5,809 | 31.1% | 26.9% | 30.3% | 13 | 5 |

Material handling is the most frequent activity; climbing is the most expensive per case. The 31%
unmatched share is the honest cost of using rules on free text.

### 5. Where it concentrates

- 211 trade-by-exposure cells; 33 of them (16%) carry 80% of all lost days.
- The largest single cell is poured concrete × contact with objects (1,969 cases, 46,886 days),
  followed by roofing × falls (784 cases, 43,456 days, 3 deaths).
- Top 10% of establishments: 44.9% of cases, 45.2% of lost days, 29.7% of hours. Rank correlation
  between log hours and case count: 0.54.
- 29.7% of establishments report exactly one case; 12.5% report ten or more.

### 6. When

Cases peak in August (1,938) and bottom out in December (1,150), and concentrate between 09:00 and
11:00 (37.1% of cases with a known incident time). Weekends carry 4.4% of cases with no difference
in severity, so there is no weekend effect here to act on. 14.1% of cases have no usable incident
time.

### 7. Year over year: not a trend

The matched panel of 593 establishments shows 3,806 cases in CY2023 against 3,398 in CY2024
(-10.7%), with 44.9% of establishments down, 18.2% flat and 36.9% up; days-away cases fell 11.8%.One year, self-reported, in a population that changed around it. It is not evidence of a safety
trend and no programme should be credited with it.

---

## What this data cannot tell you

- **Not a census, not a benchmark.** OSHA is explicit that the ITA data are not statistically
  representative of all establishments in an industry and should not be used to calculate industry
  incidence rates. Every rate here is a within-population comparison, labelled as such.
- **Large employers only.** Case detail comes from establishments with 100+ employees in Appendix B
  industries. Most US construction firms are far smaller, so the small-contractor segment, where a
  great deal of the risk sits, is largely absent.
- **Establishment, not project.** A general contractor's site includes subcontractors whose cases
  land on the subcontractor's own record. Harm cannot be attributed to a project, a site or a client.
- **No task-level exposure.** Hours are per establishment per year. "Risk per hour of ladder work"
  cannot be computed from this source.
- **Machine-assigned detail.** OIICS codes are autocoded at two digits: 24.5% of cases have no
  body-part code, 3.4% no exposure code. Occupation is model-assigned with 10.5% uncoded.
- **No cause.** A concentration of falls in a trade mixes exposure, work design, supervision,
  reporting practice and site conditions. Separating those needs exposure data and site observation
  this dataset does not contain. Nothing in this project is a causal claim.
- **Deaths are understated.** Case detail captures a death only where the establishment filed it on
  a Form 300. OSHA's separate fatality and severe-injury reporting is the authoritative count, and
  23 deaths over two years is too few for trade-level inference.
- **Reporting behaviour is a confounder.** Recordability decisions, incentive schemes and
  return-to-work programmes all move these numbers. A site with a good light-duty programme shows
  more restricted days and fewer days away.
- **The reporting population changed between years** (2,744 establishments in CY2023, 1,508 in
  CY2024), which is why only the matched panel supports a year comparison.

What the data *can* support: the composition of harm in a large-employer construction population,
the relative weight of exposures and severities, and a defensible short list of where to look next.

---

## Reproduce

```bash
pip install -r requirements.txt

python analysis/build_dataset.py    # downloads both OSHA files (~208 MB), writes the construction subset
python analysis/analyze.py          # writes data/derived/*.csv and data/dashboard_payload.json
python analysis/make_dashboard.py   # renders index.html
python analysis/build_notebook.py   # rebuilds and executes the notebook
```

The raw OSHA downloads are not committed. `data/construction_cases_2023_2024.csv.gz` (1.8 MB) is, so
`analyze.py`, the dashboard and the notebook all run without network access.

## Repository layout

```
index.html                          the dashboard (self-contained, Plotly from CDN)
notebooks/01_hse_analysis.ipynb     the analysis, with outputs
analysis/build_dataset.py           download + filter
analysis/activity_rules.py          keyword rules for the narrative field
analysis/analyze.py                 all aggregates
analysis/make_dashboard.py          payload -> index.html
analysis/build_notebook.py          build + execute the notebook
data/construction_cases_2023_2024.csv.gz   the filtered dataset
data/naics_construction_labels.csv  official 2022 NAICS titles for the 31 codes present
data/ita_benchmark.csv              case counts for all industries vs construction, per year
data/derived/*.csv                  every aggregate table quoted above
data/dashboard_payload.json         the aggregates the dashboard reads
```

## Licence

Code: MIT. Data: produced by the US federal government and in the public domain; OSHA's terms for
the Injury Tracking Application data apply. Trade names from the 2022 NAICS structure, US Census
Bureau.

---

<div dir="rtl" lang="ar">

# تحليل إصابات ومرضيات قطاع المقاولات

**ماذا تقول ١٨٧٠١ حالة إصابة ومرض مسجّلة في ٣٦٥٩ منشأة مقاولات أمريكية عن أماكن تركّز الخطر، وما لا
تستطيع هذه البيانات قوله عن أسبابه.**

لوحة المعلومات التفاعلية: **https://mayosry-png.github.io/construction-safety-analytics/**
الدفتر التحليلي مع كامل المخرجات: `notebooks/01_hse_analysis.ipynb`

## نظرة عامة

هذا المشروع تحليل بيانات حقيقية ومنشورة علنًا لسلامة وصحة العاملين في قطاع التشييد، مبني على
«بيانات تفاصيل الحالات» في تطبيق تتبّع الإصابات (ITA) التابع لإدارة السلامة والصحة المهنية
الأمريكية (OSHA). الهدف هو الإجابة عن الأسئلة التي يطرحها مدير السلامة في شركة مقاولات: أي
المهن والعمليات ومستويات الخطورة تقود الحوادث؟ وأين يتركّز الخطر؟ وما الذي تستطيع الأرقام إثباته
وما لا تستطيع؟

المخرج النهائي ثلاثة أشياء: لوحة معلومات تفاعلية بصفحة واحدة، ودفتر تحليلي منفَّذ يشرح كل خطوة،
وهذا الملف الذي يلخّص البيانات والمنهج والنتائج والقيود. كل رقم في المشروع يُحسب من الشيفرة، ولا
يوجد رقم مكتوب يدويًا.

## البيانات ومصدرها

المصدر: OSHA، صفحة *Establishment Specific Injury and Illness Data (Injury Tracking Application)*
على الرابط <https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data>

- تفاصيل الحالات للسنة التقويمية ٢٠٢٣ (ملف مُرمَّز وفق نظام OIICS، محدَّث في ديسمبر ٢٠٢٥).
- تفاصيل الحالات للسنة التقويمية ٢٠٢٤ (محدَّث في أبريل ٢٠٢٦).
- دليل الحقول (Data Dictionary) ودليل المستخدم المنشوران على الصفحة نفسها.
- أسماء الأنشطة من هيكل NAICS لعام ٢٠٢٢ المنشور من مكتب الإحصاء الأمريكي.

بعد تصفية القطاع (الرمز ٢٣ في NAICS) صار لدينا ١٨٧٠١ حالة من ٤٢٥٢ «منشأة‑سنة»: ١١٣٦٠ حالة من
٢٧٤٤ منشأة في ٢٠٢٣، و٧٣٤١ حالة من ١٥٠٨ منشآت في ٢٠٢٤، بما يعادل نحو ٢٫٠٥ مليار ساعة عمل
مبلَّغ عنها، أي ما يقارب ١٫٠٣ مليون سنة عمل بدوام كامل.

**حدود التغطية.** هذه البيانات لا تغطي القطاع كله. تفاصيل الحالات تُطلب من المنشآت التي لديها ١٠٠
موظف أو أكثر في الأنشطة المدرجة في الملحق «ب» من اللائحة ١٩٠٤. أما ملف ٢٠٢٣ فيضم أيضًا منشآت من
فئة ٢٠ إلى ٩٩ موظفًا سلّمت بياناتها اختياريًا، وملف ٢٠٢٤ لا يضمها. لذلك تمثّل حالات المقاولات هنا
نحو ١٫٣٪ و١٫١٪ من إجمالي حالات الملفين، وهي نسبة لا تعبّر عن حجم إصابات المقاولات في الاقتصاد
الأمريكي، بل عن نسبة المنشآت الكبيرة التي تسلّم تفاصيل الحالات.

## المنهج

1. تنزيل الملفين الرسميين، وقراءتهما على دفعات، والاحتفاظ بالحالات التي يبدأ رمز NAICS فيها بـ«٢٣»
   فقط.
2. إزالة التكرار في حقلي ساعات العمل وعدد الموظفين، لأنهما يُسجَّلان على مستوى المنشأة ويتكرران في كل
   صف حالة؛ جمعهما دون إزالة التكرار يضخّم مقام المعدلات بعدد الحالات.
3. حساب المعدلات على أساس ٢٠٠٠٠٠ ساعة (١٠٠ عامل بدوام كامل لسنة)، مع التنبيه إلى أن OSHA تنص على
   أن بيانات ITA ليست عينة ممثلة لكل منشآت القطاع ولا تصلح لحساب معدلات إصابة على مستوى النشاط
   الصناعي. لذلك كل المعدلات هنا مقارنات داخل هذه المجموعة المبلِّغة فقط.
4. تجميع رموز OIICS (نوع الإصابة، والحدث أو التعرّض، والعضو المصاب) بحسب الرقم الأول من الرمز، لأن
   الملفين يستخدمان صياغات مختلفة للرمز نفسه. هذه الرموز تُسنَد آليًا من نص الرواية على مستوى رقمين
   فقط، وهي ليست ترميزًا بشريًا.
5. تصنيف المهنة عبر وصف الوظيفة الحر الذي يقرأه نموذج NIOCCS؛ الحالات غير المصنَّفة (١٠٫٥٪)
   تُستبعد من ترتيب المهن ولا تُوزَّع اعتباطيًا.
6. فصل «أيام الغياب» عن «أيام العمل المقيَّد»، وجمعهما فقط في مؤشر واحد يُسمّى صراحة «أيام غياب أو
   تقييد».
7. بناء عشر قواعد كلمات مفتاحية متتابعة لتصنيف ما كان العامل يؤديه قبل الحادث، بنسبة مطابقة ٦٨٫٩٪،
   مع عرض القواعد كاملة والتنبيه إلى أنها أداة فرز لا تصنيف معتمد.
8. مقارنة السنة الثالثة والرابعة والعشرين على «لوحة متطابقة» تضم ٥٩٣ منشأة فقط سجّلت في السنتين، لأن
   مجموعة المنشآت المبلِّغة تغيّرت بينهما.

## النتائج

**١. التكرار ليس خطورة.** التعرّض للأجسام والمعدات يمثّل ٤٦٫٢٪ من الحالات مقابل ٢٨٫٤٪ فقط من أيام
العمل المفقودة، بينما تمثّل السقوط والتعثّر ٢١٫٢٪ من الحالات و٣٤٫٣٪ من الأيام المفقودة وتسعة من
أصل ثلاثة وعشرين حالة وفاة. أي أن مطاردة عدد البلاغات توجّه الجهد إلى التعرّض الخطأ.

**٢. المهن الأكثر عددًا ليست الأكثر خطورة.** الخرسانة المصبوبة (٣٩٠٤ حالات) وأعمال الأسطح (٢٧٤٢)
تتصدّران العدد، لكن المعدل لكل ٢٠٠ ألف ساعة داخل هذه المجموعة يضع التأطير (٦٫٩٠) والطرق والجسور
(٤٫٠٧) وأعمال الأساسات الأخرى (٣٫٧١) فوق متوسط القطاع (١٫٨٢) بفارق كبير، بينما يقع الهياكل الفولاذية
والخرسانة الجاهزة (٠٫٧٠) أدنى منه رغم ١٢٧٠ حالة.

**٣. أخطر نمط تشغيلي هو العمل على ارتفاع.** الحالات التي يصف فيها النص الصعود أو العمل على سلّم أو
سقالة أو سطح تمثّل ١٣٫٢٪ من الحالات و١٧٫٦٪ من الأيام المفقودة وستة من أصل ٢٣ وفاة، وهي أعلى نسبة
حالات يترتّب عليها غياب (٤٢٫٣٪، بوسيط ٢١ يومًا).

**٤. الخطر لا يتركّز في «عدد قليل من المواقع السيئة».** أعلى ١٠٪ من المنشآت من حيث عدد الحالات
تحتوي ٤٤٫٩٪ من الحالات، لكنها تحتوي أيضًا ٢٩٫٧٪ من ساعات العمل المبلَّغ عنها. ومن بين ٧٢ منشأة كبيرة
بما يكفي للحكم، ستّ فقط بلغت ١٫٥ ضعف الحجم المتوقّع من ساعاتها. التركّز موجود، لكنه في معظمه حجم
المنشأة لا سوء أدائها.

**٥. الشكل الزمني.** أعلى عدد للحالات في أغسطس (١٩٣٨) وأدنى عدد في ديسمبر (١١٥٠)، والذروة اليومية
بين التاسعة والحادية عشرة صباحًا (٣٧٫١٪ من الحالات ذات وقت معروف). ولا يوجد فرق في الخطورة بين
عطلة الأسبوع وأيام العمل.

## ما لا تستطيع هذه البيانات قوله

- ليست إحصاءً شاملًا ولا مرجعًا للمعدلات: OSHA تنص صراحة على أنها ليست ممثلة لكل منشآت القطاع.
- تغطي المنشآت الكبيرة (١٠٠ موظف أو أكثر) في أنشطة محددة، ومقاولو الحجم الصغير غائبون عنها في
  الأغلب.
- الوحدة هي «المنشأة» لا «المشروع»؛ فلا يمكن نسبة الضرر إلى موقع أو عميل أو مقاول باطن بعينه.
- لا توجد مقامات على مستوى المهمة: الساعات تُسجَّل للمنشأة في السنة، فلا يمكن حساب «خطر الساعة من
  العمل على السلّم».
- التفاصيل الفنية (الحدث، والعضو المصاب، والمهنة) مُسنَدة آليًا: ٢٤٫٥٪ من الحالات بلا رمز للعضو
  المصاب، و٣٫٤٪ بلا رمز للحدث، و١٠٫٥٪ من المهن غير مصنَّفة.
- لا شيء هنا يثبت السببية. تركّز السقوط في مهنة ما يخلط بين حجم التعرّض وتصميم العمل والإشراف
  وسلوك التبليغ وظروف الموقع، ولا تفصل البيانات بينها.
- الوفيات أقل من الواقع، لأن تفاصيل الحالات تسجّل الوفاة فقط إذا أُدرجت في النموذج ٣٠٠، ولأن ٢٣
  وفاة على مدى سنتين عدد صغير جدًا لأي استنتاج على مستوى المهنة.
- سلوك التبليغ نفسه عامل مُلبِس: قرارات قابلية التسجيل وبرامج العودة المبكرة إلى العمل تغيّر
  الأرقام في الاتجاهين.

ما تدعمه البيانات فعلًا: تركيب الضرر في مجموعة كبيرة من منشآت المقاولات، والوزن النسبي لأنواع
التعرّض ومستويات الخطورة، وقائمة قصيرة قابلة للدفاع عن أماكن البحث التالية.

## إعادة الإنتاج

```bash
pip install -r requirements.txt
python analysis/build_dataset.py
python analysis/analyze.py
python analysis/make_dashboard.py
python analysis/build_notebook.py
```

ملفات OSHA الخام غير مضمّنة في المستودع (نحو ٢٠٨ ميغابايت)، أما مجموعة المقاولات المصفّاة (١٫٨
ميغابايت) فضمّنها لتشغيل التحليل دون اتصال بالشبكة.

## الترخيص

الشيفرة برخصة MIT. البيانات من إنتاج الحكومة الفيدرالية الأمريكية وهي في الملك العام، وتنطبق عليها
شروط استخدام بيانات ITA المنشورة من OSHA.

</div>
