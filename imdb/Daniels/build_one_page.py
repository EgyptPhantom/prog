"""Temporary builder for the consolidated, self-contained IMDB HTML report."""

import base64
import html
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "report"
metrics = json.loads((REPORT / "metrics.json").read_text(encoding="utf-8"))
experiments = metrics["experiments"]
final = metrics["final_model"]
baseline = experiments[0]
best_name = max(experiments, key=lambda row: row["accuracy"])["name"]

rows = []
for result in experiments:
    is_best = result["name"] == best_name
    rows.append(
        f'<tr class="{"best" if is_best else ""}"><td>{html.escape(result["name"])}</td>'
        f'<td class="num">{result["accuracy"]:.2%}</td>'
        f'<td class="num">{result["f1"]:.2%}</td>'
        f'<td class="num">{result["vocabulary"]:,}</td>'
        f'<td class="bar"><i style="width:{result["accuracy"]:.1%}"></i></td></tr>'
    )

figures = []
for filename, heading, caption in (
    ("1_feature_importance.png", "Svarīgākie vārdi un frāzes", "Zaļi vārdi veicina pozitīvu, sarkani — negatīvu prognozi."),
    ("2_confusion_matrix.png", "Kļūdu matrica", "Parāda pareizās un sajauktās pozitīvās un negatīvās klases."),
    ("3_experiment_comparison.png", "Eksperimentu salīdzinājums", "Accuracy un F1 katram izmēģinātajam variantam."),
    ("4_confidence_histogram.png", "Prognožu pārliecība", "Pareizo un kļūdaino prognožu varbūtību sadalījums."),
    ("5_roc_precision_recall.png", "ROC un Precision–Recall", "Papildu testa kopas diagnostikas līknes."),
):
    encoded = base64.b64encode((REPORT / filename).read_bytes()).decode("ascii")
    figures.append(
        f'<figure><h3>{html.escape(heading)}</h3><img src="data:image/png;base64,{encoded}" '
        f'alt="{html.escape(heading)}"><figcaption>{html.escape(caption)}</figcaption></figure>'
    )

error_blocks = []
for block in re.split(r"(?m)^## ", (REPORT / "errors.txt").read_text(encoding="utf-8")):
    if block.strip():
        error_blocks.append(f'<article class="error"><pre>{html.escape(block.strip())}</pre></article>')

sample_text = (ROOT / "training_samples.txt").read_text(encoding="utf-8").splitlines()
sample_blocks = []
for i in range(0, len(sample_text), 4):
    chunk = sample_text[i:i + 4]
    if len(chunk) >= 3:
        sample_blocks.append(
            '<article class="sample">'
            f'<b>{html.escape(chunk[0])}</b>'
            f'<p><span>RAW</span> {html.escape(chunk[1].removeprefix("RAW:   "))}</p>'
            f'<p><span>CLEAN</span> {html.escape(chunk[2].removeprefix("CLEAN: "))}</p>'
            '</article>'
        )

xray = (REPORT / "word_highlighting.html").read_text(encoding="utf-8")
style_match = re.search(r"<style>(.*?)</style>", xray, re.S)
xray_style = style_match.group(1) if style_match else ""
xray_body = xray.split("</style>", 1)[-1].rsplit("</html>", 1)[0]
xray_body = re.sub(r"(?is)^.*?<h1>", "<h3>", xray_body, count=1)
xray_body = xray_body.replace("</h1>", "</h3>", 1)
xray_body = re.sub(r"<p>.*?</p>", "", xray_body, count=1, flags=re.S)
for selector in ("body", ".card", ".meta", ".ok", ".bad", "span[title]"):
    scoped = ".xray " + selector
    xray_style = re.sub(rf"(?<![\w-]){re.escape(selector)}(?=\s*\{{)", scoped, xray_style)

summary = (ROOT / "report.md").read_text(encoding="utf-8")
requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

page = f'''<!doctype html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IMDB sentimenta klasifikators — atskaite</title>
<style>
:root {{ --pos:#218447; --neg:#bd382f; --ink:#1d2330; --muted:#586273; --line:#d9dee7; --bg:#f4f6f9; --blue:#3977bd; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font:16px/1.6 "Segoe UI",system-ui,sans-serif; color:var(--ink); background:var(--bg); }}
main {{ max-width:1000px; margin:0 auto; padding:32px 20px 60px; }}
h1 {{ font-size:30px; margin:0 0 5px; }} h2 {{ margin:40px 0 10px; font-size:23px; }} h3 {{ margin:0 0 9px; font-size:17px; }}
p {{ margin:10px 0; }} .lead {{ color:var(--muted); margin:0 0 24px; }}
nav {{ display:flex; flex-wrap:wrap; gap:8px; margin:0 0 22px; }}
nav a {{ color:var(--ink); text-decoration:none; padding:5px 11px; border:1px solid var(--line); border-radius:99px; background:white; font-size:14px; }}
nav a:hover {{ border-color:var(--blue); }}
.stats {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:18px 0 26px; }}
.stat,.box,figure,.error,.sample {{ background:#fff; border:1px solid var(--line); border-radius:10px; }}
.stat {{ padding:14px 16px; }} .stat b {{ display:block; font-size:28px; }} .stat span {{ color:var(--muted); font-size:14px; }}
.box {{ padding:16px 18px; overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; }} th,td {{ text-align:left; padding:8px; border-bottom:1px solid var(--line); vertical-align:top; }}
th {{ color:var(--muted); font-weight:600; }} .num {{ text-align:right; white-space:nowrap; font-variant-numeric:tabular-nums; }}
tr.best td {{ font-weight:700; background:#edf7ef; }} td.bar {{ width:23%; }} td.bar i {{ display:block; height:9px; background:var(--blue); border-radius:3px; margin-top:5px; }}
figure {{ margin:14px 0; padding:14px 16px; }} figure img {{ width:100%; height:auto; display:block; margin:0 auto; }} figcaption {{ color:var(--muted); font-size:14px; margin-top:8px; }}
.positive {{ color:var(--pos); font-weight:650; }} .negative {{ color:var(--neg); font-weight:650; }}
.notes {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:12px; }} .notes article {{ background:#fff; border:1px solid var(--line); border-left:4px solid var(--blue); border-radius:8px; padding:13px 15px; }}
.error {{ padding:12px 15px; margin:12px 0; }} .error pre {{ margin:0; white-space:pre-wrap; overflow-wrap:anywhere; font:13px/1.55 Consolas,monospace; color:#263344; }}
.sample {{ padding:12px 15px; margin:10px 0; }} .sample p {{ color:#344054; font-size:14px; }} .sample span {{ display:inline-block; min-width:56px; font-weight:700; color:var(--muted); }}
code {{ color:#293a50; background:#eef1f5; padding:1px 5px; border-radius:4px; }}
details {{ background:white; border:1px solid var(--line); border-radius:9px; padding:12px 15px; margin:12px 0; }} summary {{ cursor:pointer; font-weight:650; }}
.xray {{ padding:8px 14px; background:white; color:#1d2330; border-radius:8px; overflow-x:auto; }}
.xray .card {{ border:1px solid #d5d9de; border-radius:8px; padding:10px 13px; margin:12px 0; background:#fff; }}
.xray .meta {{ font-size:13px; color:#475467; }} .xray .ok {{ color:#218447; }} .xray .bad {{ color:#bd382f; }}
.xray span[title] {{ border-radius:3px; padding:1px; }}
.commands {{ background:#f0f3f7; border-radius:7px; padding:12px 14px; overflow-x:auto; color:#263344; }}
.footer {{ color:var(--muted); font-size:13px; border-top:1px solid var(--line); padding-top:14px; margin-top:35px; }}
@media(max-width:600px) {{ main {{ padding:22px 12px 45px; }} h1 {{ font-size:25px; }} th,td {{ font-size:12px; padding:6px; }} td.bar {{ display:none; }} }}
{xray_style}
</style></head><body><main>
<h1>IMDB filmu atsauksmju sentimenta klasifikators</h1>
<p class="lead">Modelis no angļu valodas atsauksmes teksta prognozē pozitīvu vai negatīvu sentimentu. Apmācīts uz 25 000 atsauksmju un novērtēts uz atsevišķām 25 000 testa atsauksmēm.</p>
<nav><a href="#rezultati">Rezultāti</a><a href="#grafiki">Grafiki</a><a href="#eksperimenti">Eksperimenti</a><a href="#paraugi">Paraugi</a><a href="#kludas">Kļūdu analīze</a><a href="#rentgens">Teksta rentgens</a><a href="#interaktivi">Interaktīva pārbaude</a></nav>
<div class="stats">
<div class="stat"><b>{final['accuracy']:.2%}</b><span>Gala modeļa accuracy</span></div>
<div class="stat"><b>{final['f1']:.2%}</b><span>Gala modeļa F1</span></div>
<div class="stat"><b>+{(final['accuracy']-baseline['accuracy'])*100:.2f} pp</b><span>pieaugums pret baseline ({baseline['accuracy']:.2%})</span></div>
<div class="stat"><b>8</b><span>salīdzināti modeļa varianti</span></div>
</div>

<h2 id="rezultati">Rezultāti</h2>
<div class="box"><p>Gala modelis: <code>TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)</code> un <code>LogisticRegression(C=10)</code>. Teksts tiek tīrīts no HTML tagiem, HTML entītijas tiek atkodētas, atstarpes normalizētas un burti pārvērsti mazajos. Vārdnīca tiek pielāgota tikai treniņa datiem.</p>
<p class="positive">Pozitīva atsauksme: {final['accuracy']:.2%} accuracy · {final['f1']:.2%} F1.</p></div>

<h2 id="eksperimenti">Eksperimenti</h2>
<div class="box"><table><thead><tr><th>Eksperiments</th><th class="num">Accuracy</th><th class="num">F1</th><th class="num">Pazīmes</th><th></th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<div class="notes" style="margin-top:16px">
<article><b>Bigrammas</b><p>Unigrammas dod {baseline['accuracy']:.2%}; bigrammas ar 20 000 pazīmēm sasniedz {next(x['accuracy'] for x in experiments if 'Bigrams (1' in x['name']):.2%}. Tās uztver frāzes, piemēram, “not good”.</p></article>
<article><b>Vārdnīcas izmērs</b><p>5 000 pazīmju variants dod mazāku rezultātu nekā 20 000 — pārāk mazs limits var atmest noderīgus vārdus.</p></article>
<article><b>Algoritmi un stopvārdi</b><p>MultinomialNB, LogisticRegression un LinearSVC rezultāti atšķiras. Stopvārdu filtrs neuzlaboja rezultātu pat ar saglabātiem noliegumiem, tāpēc gala modelī tos neizmetu.</p></article>
</div></div>

<h2 id="grafiki">Grafiskā atskaite</h2>
{figures[0]}
{figures[1]}
{figures[2]}
<details><summary>Papildu diagnostikas grafiki</summary>{figures[3]}{figures[4]}</details>

<h2 id="paraugi">Apskatītie treniņa paraugi</h2>
<p class="lead">Pieci nejauši paraugi pirms un pēc tīrīšanas; parādīti īsi fragmenti.</p>
{''.join(sample_blocks)}

<h2 id="kludas">Trīs pārliecinošākās kļūdainās prognozes</h2>
<div class="box"><p>Modelis ir ļoti pārliecināts par pozitīvu klasi, lai gan testa etiķete ir negatīva. Diviem piemēriem tekstā ir izteiktas uzslavas, tāpēc iespējama marķējuma nesakritība. Trešajā atsauksmē ir daudz uzslavu, bet arī ierobežots ieteikums; TF‑IDF vārdu biežumi nespēj pilnībā novērtēt atsauksmes kopējo toni.</p>{''.join(error_blocks)}</div>

<h2 id="rentgens">Teksta rentgens</h2>
<div class="box"><p>Zaļš vārds veicina pozitīvu, sarkans — negatīvu prognozi. Jo spilgtāks fons, jo lielāks koeficients. Modelis izmanto arī bigrammas; rentgenā redzami atsevišķu vārdu svari.</p><div class="xray">{xray_body}</div></div>

<h2 id="interaktivi">Interaktīva pārbaude</h2>
<div class="box"><p>Python programma ļauj ievadīt savu atsauksmi angļu valodā un parāda klasi kopā ar <code>predict_proba</code> pārliecības procentu.</p>
<pre class="commands">python imdb_project.py --interactive-only</pre>
<p>Ja modelis vēl nav apmācīts, vispirms palaid <code>python imdb_project.py</code>. Nepieciešamās bibliotēkas ir <code>requirements.txt</code>. Apmācīto modeli vari lejupielādēt atsevišķi: <a href="imdb_model.joblib" download>imdb_model.joblib</a>.</p></div>

<h2>Projekta faili</h2><div class="box"><ul>
<li><code>imdb_project.py</code> — datu apstrāde, eksperimenti, apmācība un interaktīvā pārbaude.</li>
<li><code>requirements.txt</code> — Python bibliotēkas.</li><li><code>report.md</code> un <code>report/</code> — teksta atskaite, metriku dati un attēlu faili.</li>
<li><code>imdb_model.joblib</code> — apmācītais modelis interaktīvai prognozēšanai.</li></ul>
<p>Datu kopas parquet fails atrodas ignorētajā <code>imdb/data/</code> kešā, nevis iesnieguma mapē.</p></div>
<footer class="footer">IMDB sentimenta klasifikatora atskaite · Daniels</footer>
</main></body></html>'''

output = ROOT / "imdb_viss_viena_lapa.html"
output.write_text(page, encoding="utf-8")
print(f"Created {output.name}: {output.stat().st_size:,} bytes")
