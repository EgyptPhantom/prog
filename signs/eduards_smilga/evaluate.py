"""Novērtē pēc validācijas izvēlēto modeli un uzzīmē atskaiti."""
import json
from html import escape
from textwrap import fill

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
import numpy as np
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix
import torch

from model import (CLASS_NAMES, DATA_DIR, HERE, REPORT, SEED, Images, atomic_json,
                   cached_images, get_gtsrb_data, make_model, setup, split_train_val)
from train import overfit_start

IDS = np.arange(len(CLASS_NAMES))
GREEN, RED = "#146447", "#b43137"


def save(fig, name):
    fig.savefig(REPORT / name, dpi=125, bbox_inches="tight")
    plt.close(fig)


def photo(ax, image, caption="", correct=None):
    ax.imshow(image, interpolation="nearest")
    ax.set(xticks=[], yticks=[], xlabel=caption)
    for spine in ax.spines.values():
        if correct is None:
            spine.set_visible(False)
        else:
            spine.set_color(GREEN if correct else RED)
            spine.set_linewidth(3)


@torch.inference_mode()
def predict(net, data):
    batches = []
    for indices in data.batches(512):
        x, _ = data.batch(indices)
        # Double precizitātes softmax uz CPU ļauj sakārtot arī ļoti tuvas pārliecības.
        batches.append(net(x).cpu().double().softmax(1).numpy())
    return np.concatenate(batches)


def study_classes(frame):
    counts = frame["ClassId"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(12, 3.4), layout="constrained")
    ax.bar(IDS, counts, color=GREEN)
    ax.set(xticks=IDS, xlabel="Klases numurs", ylabel="Treniņa attēlu skaits")
    ax.tick_params(axis="x", labelsize=8)
    save(fig, "class_counts.png")

    # Katrai klasei parādām divas dažādas fiziskās zīmes.
    groups = frame.assign(track=frame.Path.str.rsplit("_", n=1).str[0])
    pairs = (groups.sample(frac=1, random_state=SEED).drop_duplicates("track")
             .groupby("ClassId").head(2).sort_values("ClassId"))
    pairs_rgb = cached_images(pairs)
    fig, axes = plt.subplots(9, 5, figsize=(13, 17), layout="constrained")
    for k, ax in enumerate(axes.flat):
        if k >= len(CLASS_NAMES):
            ax.set_visible(False)
            continue
        left, right = pairs_rgb[pairs.ClassId.to_numpy() == k]
        photo(ax, np.concatenate([left, right], axis=1), fill(f"{k} · {CLASS_NAMES[k]}", 26))
    save(fig, "class_examples.png")
    return (f'Treniņa daļā vismazāk piemēru ir klasei «{CLASS_NAMES[counts.idxmin()]}» '
            f'({counts.min()}), visvairāk klasei «{CLASS_NAMES[counts.idxmax()]}» '
            f'({counts.max()}). Zem diagrammas katram klases numuram redzamas divas dažādas fiziskās zīmes.')


def experiments_plot(rows):
    fig, ax = plt.subplots(figsize=(8, 3.5), layout="constrained")
    y = np.arange(len(rows))
    for offset, field, label, color in ((-.17, "val_accuracy", "Accuracy", GREEN),
                                        (.17, "val_macro_f1", "Macro F1", "#3b6594")):
        values = [100 * r[field] for r in rows]
        bars = ax.barh(y+offset, values, height=.32, label=label, color=color)
        ax.bar_label(bars, fmt="%.2f", padding=3, fontsize=9)
    ax.set(yticks=y, yticklabels=[r["name"] for r in rows], xlabel="Validācijas rezultāts (%)",
           xlim=(0, 108))
    ax.invert_yaxis()
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=2)
    save(fig, "experiments.png")


def gallery_indices(rgb, truth, pred):
    # Četras rindas: tumsa, izplūdums, perspektīva un nejauši piemēri.
    gray = rgb.mean(-1, dtype=np.float32)
    light = gray.mean((1, 2))
    center = gray[:, 1:-1, 1:-1]
    lap = (gray[:, :-2, 1:-1] + gray[:, 2:, 1:-1] + gray[:, 1:-1, :-2] +
           gray[:, 1:-1, 2:] - 4*center)
    blur = lap.std((1, 2)) / gray.std((1, 2)).clip(1)
    del lap, center, gray
    # Uz apaļajām ātruma zīmēm novērtējam sarkanās apmales slīpumu
    # pēc tā, cik atšķirīgs ir augšējās un apakšējās daļas horizontālais centrs.
    r, g, b = [rgb[:, :, :, i].astype(np.int16) for i in range(3)]
    rim = (r > g+24) & (r > b+24)
    def x_center(rows):
        cols = rim[:, rows, :].sum(axis=1)
        return (cols * np.arange(32)).sum(1) / cols.sum(1).clip(1), cols.sum(1)
    top, top_n = x_center(slice(4, 13))
    bottom, bottom_n = x_center(slice(19, 28))
    slant = np.where((truth <= 8) & (top_n > 8) & (bottom_n > 8),
                     abs(top-bottom), -1)
    orders = [np.argsort(light), np.argsort(np.where(light > 45, blur, np.inf)),
              np.argsort(-slant), np.random.default_rng(SEED).permutation(len(rgb))]
    chosen = []
    for order in orders:
        classes = set()
        for i in order:
            if i not in chosen and truth[i] not in classes:
                chosen.append(int(i))
                classes.add(truth[i])
                if len(classes) == 4:
                    break
    # Vienu kļūdu rādām arī tad, ja nejaušā izlase trāpījusi tikai pareizās atbildēs.
    wrong = np.flatnonzero(truth != pred)
    if len(wrong) and np.all(truth[chosen] == pred[chosen]):
        chosen[-1] = int(wrong[0])
    return chosen


def guesses_plot(rgb, truth, probs, order):
    selected = gallery_indices(rgb, truth, order[:, 0])
    fig, axes = plt.subplots(4, 4, figsize=(13, 14), layout="constrained")
    titles = ["Tumšākie kadri", "Izplūdušas kontūras", "Slīpa apmale", "Dažādas zīmes"]
    for row, axes_row in enumerate(axes):
        for col, ax in enumerate(axes_row):
            i = selected[row*4+col]
            text = []
            for n, k in enumerate(order[i, :2], start=1):
                text.append(fill(f"{n}. {CLASS_NAMES[k]} · {probs[i,k]:.2%}", 33))
            photo(ax, rgb[i], "\n".join(text), truth[i] == order[i, 0])
            ax.xaxis.label.set_fontsize(9)
            ax.set_title(fill(f"Īstā klase · {CLASS_NAMES[truth[i]]}", 30), fontsize=10)
        axes_row[0].set_ylabel(titles[row], fontsize=11, fontweight="bold")
    save(fig, "predictions.png")
    return f'No šiem 16 piemēriem pareizi atpazīti {sum(truth[selected] == order[selected, 0])}. Zaļš rāmis apzīmē pareizu pirmo minējumu, sarkans rāmis apzīmē kļūdu, un zem katra attēla ir divi ticamākie varianti.'


def confusion_plot(truth, predicted):
    cm = confusion_matrix(truth, predicted, labels=IDS)
    fig, ax = plt.subplots(figsize=(11, 9.5), layout="constrained")
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad("#f2f2ef")
    pic = ax.imshow(np.ma.masked_equal(cm, 0), cmap=cmap, norm=LogNorm(vmin=1, vmax=cm.max()))
    ax.set(xticks=IDS, yticks=IDS, xlabel="Modeļa prognozētā klase", ylabel="Īstā klase")
    ax.tick_params(labelsize=7)
    fig.colorbar(pic, ax=ax, label="Attēlu skaits (logaritmiska skala)")
    save(fig, "confusion_matrix.png")
    total = np.triu(cm + cm.T, 1)
    pairs = []
    for idx in np.argsort(-total.ravel(), kind="stable")[:3]:
        a, b = np.unravel_index(idx, total.shape)
        pairs.append(dict(a=CLASS_NAMES[a], b=CLASS_NAMES[b], ab=int(cm[a,b]), ba=int(cm[b,a])))
    return pairs


@torch.inference_mode()
def filter_maps(net, data, i):
    x, _ = data.batch(torch.tensor([i]))
    maps = net.features[0](x)[0, :8].cpu().numpy()
    rgb = data.rgb[i].cpu().numpy()
    fig, axes = plt.subplots(3, 3, figsize=(7, 7), layout="constrained")
    photo(axes.flat[0], rgb, "Zīme tīkla ievadē")
    for n, (ax, channel) in enumerate(zip(list(axes.flat)[1:], maps), 1):
        ax.imshow(channel, cmap="gray", interpolation="nearest")
        ax.set(xticks=[], yticks=[], xlabel=f"{n}. filtrs")
    save(fig, "filters.png")
    grey = rgb.mean(-1)
    dy, dx = np.gradient(grey)
    edges = np.hypot(dx, dy)
    def best_match(signal):
        return max(range(len(maps)), key=lambda k: abs(np.corrcoef(maps[k].ravel(), signal.ravel())[0,1]))+1
    return (f'Šajā «{CLASS_NAMES[int(data.labels[i].item())]}» attēlā ar gaišo un tumšo laukumu '
            f'izvietojumu visciešāk saistīta {best_match(grey)}. filtra atbilde, bet ar '
            f'spilgtuma maiņu pie malām — {best_match(edges)}. filtra atbilde. '
            'Katras pelēktoņu kartes kontrasts pielāgots atsevišķi, lai var saskatīt detaļas.')


def error_reason(row, guess):
    # Vispārīgs skaidrojums pēc abu klašu formas, ja atkārtotā treniņā kļūdas mainās.
    actual = int(row.ClassId)
    # Šo trīs oriģinālfoto detaļas pārbaudītas vizuāli. Piezīme der tikai
    # tam pašam attēlam un minējumam arī pēc jauna treniņa.
    notes = {
        ("Test/02494.png", 2, 1): "Foto ir tumšs, un uz pirmā cipara krīt gaišs plankums. "
            "Cipara 5 kreisā mala pazūd ēnā, tāpēc pārējie vilcieni var izskatīties pēc 3.",
        ("Test/04833.png", 30, 23): "Zīmes iekšpuse ir gandrīz balta. Sniegpārslas stari "
            "saplūst dažos tumšos, slīpos vilcienos, kas var atgādināt sānslīdes pēdas.",
        ("Test/08051.png", 3, 5): "Zīme ir ēnā, un tumšās pikseļu rindas saplūst. "
            "Cipara 6 augšējais atvērums ir grūti saskatāms, tāpēc tas var līdzināties 8.",
    }
    note = notes.get((row.Path, actual, guess))
    if note:
        return note
    if actual <= 8 and guess <= 8:
        return "Abām zīmēm ir apaļa apmale. Mazajā ievades attēlā klases atšķir tikai ciparu līnijas."
    if 18 <= actual <= 31 and 18 <= guess <= 31:
        return "Abām zīmēm ir trīsstūrveida apmale. Pēc samazināšanas līdz 32 × 32 pikseļiem centrālā simbola detaļas var saplūst."
    if 33 <= actual <= 40 and 33 <= guess <= 40:
        return "Abām zīmēm ir līdzīgs zils fons. Virzienu atšķir balto bultu gali un izliekumi."
    return (f"Sākotnējā attēla izmērs ir {row.Width} × {row.Height} pikseļi. "
            "Iespējams, samazinātajā attēlā kontūra deva spēcīgāku signālu nekā zīmes iekšējais simbols.")


def top_errors(frame, truth, probs, order):
    wrong = np.flatnonzero(truth != order[:, 0])
    conf = probs[np.arange(len(probs)), order[:, 0]]
    worst = wrong[np.argsort(-conf[wrong], kind="stable")[:3]]
    errors = []
    for n, i in enumerate(worst, 1):
        row = frame.iloc[i]
        name = f"error_{n}.png"
        with Image.open(DATA_DIR / row.Path) as original:
            original.convert("RGB").save(REPORT / name)
        guess = int(order[i, 0])
        errors.append(dict(image=name, source=row.Path, actual=CLASS_NAMES[truth[i]],
                           predicted=CLASS_NAMES[guess], confidence=float(conf[i]),
                           reason=error_reason(row, guess)))
    return errors


def write_report(result, experiments, captions):
    titles = ["Treniņa un validācijas līknes", "Klašu sadalījums un piemēri", "Eksperimentu salīdzinājums",
              "Ko modelis redz 16 testa kadros?", "Biežāk jauktās zīmes", "Pirmā slāņa filtru redze",
              "Trīs pārliecinātākās kļūdas"]
    pictures = [["curves.png"], ["class_counts.png", "class_examples.png"], ["experiments.png"],
                ["predictions.png"], ["confusion_matrix.png"], ["filters.png"], []]
    nav = "".join(f'<li><a href="#att-{n}">{escape(t)}</a></li>' for n,t in enumerate(titles, 1))
    sections = []
    header = "<tr><th>Variants</th><th>Accuracy</th><th>Macro F1</th><th>Labākā / visas epohas</th><th>Laiks (s)</th></tr>"
    rows = "".join(f"<tr><td>{escape(r['name'])}</td><td>{r['val_accuracy']:.2%}</td>"
                   f"<td>{r['val_macro_f1']:.4f}</td><td>{r['best_epoch']} / {r['epochs']}</td>"
                   f"<td>{r['seconds']:.1f}</td></tr>" for r in experiments)
    for n, (title, names, caption) in enumerate(zip(titles, pictures, captions), 1):
        content = "".join(f'<img src="{file}" alt="{escape(title)} ({j})">' for j,file in enumerate(names, 1))
        if n == 3:
            content += f"<table>{header}{rows}</table>"
        if n == 7:
            content += '<div class="errors">'
            for e in result["errors"]:
                content += (f'<article><img src="{e["image"]}" alt="{escape(e["actual"])}">'
                            f'<h3>{escape(e["actual"])} → {escape(e["predicted"])}</h3>'
                            f'<p>Pārliecība {e["confidence"]:.5%}</p><p>{escape(e["reason"])}</p></article>')
            content += "</div>"
        sections.append(f'<section id="att-{n}"><h2>{n}. att. {escape(title)}</h2>'
                        f'<p>{escape(caption)}</p>{content}</section>')
    page = f"""<!doctype html><html lang="lv"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Ceļa zīmju atpazīšana · Eduards Smilga</title>
<style>
*{{box-sizing:border-box}} body{{margin:0 auto;padding:24px;max-width:1080px;font:17px/1.5 system-ui;color:#192f35}}
header{{border-bottom:3px solid #19705c}} h1{{font-size:clamp(2rem,5vw,3rem);margin-bottom:0}}
h2{{font-size:1.55rem}} nav ol{{columns:2;padding-left:28px}} a{{color:#125d55}} section{{margin:55px 0}}
img{{display:block;max-width:100%;height:auto;margin:15px auto}} section p{{max-width:85ch}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}} td,th{{text-align:left;padding:.6em;border-bottom:1px solid #abbeba}}
.errors{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:22px}} article img{{width:160px;height:160px;object-fit:contain;image-rendering:pixelated;background:#f3f5f4}}
@media(max-width:600px){{body{{padding:14px}}nav ol{{columns:1}}table{{font-size:.77rem}}td,th{{padding:4px}}}}
</style><header><h1>Ceļa zīmju atpazīšana</h1><p>Eduards Smilga · GTSRB · 43 klases</p>
<p><strong>{result['accuracy']:.2%}</strong> pareizu atbilžu ({result['correct']} no {result['images']} testa attēliem).
<strong>Macro F1 {result['macro_f1']:.4f}.</strong></p></header>
<nav aria-label="Satura rādītājs"><h2>Satura rādītājs</h2><ol>{nav}</ol></nav>
{''.join(sections)}<p><a href="classification_report.txt">Precizitāte, atguve un F1 katrai klasei</a></p></html>"""
    (REPORT / "report.html").write_text(page, encoding="utf-8")


def main():
    device = setup()
    model_path = HERE / "best_model.pt"
    if not model_path.exists():
        raise SystemExit("Vispirms palaid python train.py, lai iegūtu best_model.pt.")
    checkpoint = torch.load(model_path, map_location="cpu", weights_only=True)
    cfg = checkpoint["config"]
    experiments = json.loads((REPORT / "experiments.json").read_text(encoding="utf-8"))
    if len(experiments) != 4 or cfg not in experiments:
        raise SystemExit("Vispirms pabeidz visus četrus train.py eksperimentus.")
    net = make_model(cfg, device)
    net.load_state_dict(checkpoint["weights"])
    net.eval()
    tr, test = get_gtsrb_data()
    tr, _ = split_train_val(tr)
    data = Images(test, cfg["roi"], device)
    probs = predict(net, data)
    order = np.argsort(-probs, axis=1, kind="stable")
    pred, truth = order[:, 0], test.ClassId.to_numpy()
    report_args = dict(labels=IDS, target_names=CLASS_NAMES, zero_division=0)
    metrics = classification_report(truth, pred, output_dict=True, **report_args)
    text_report = classification_report(truth, pred, digits=4, **report_args)
    (REPORT / "classification_report.txt").write_text(text_report, encoding="utf-8")
    print(text_report)
    rgb = cached_images(test)
    classes_caption = study_classes(tr)
    experiments_plot(experiments)
    gallery_caption = guesses_plot(rgb, truth, probs, order)
    pairs = confusion_plot(truth, pred)
    # Piemēram izvēlamies skaidri saskatāmu ātruma ierobežojuma zīmi.
    speed = np.flatnonzero(truth == 1)
    sample = speed[np.argmax(rgb[speed].std(axis=(1, 2, 3)))]
    filters_caption = filter_maps(net, data, int(sample))
    errors = top_errors(test, truth, probs, order)
    history = json.loads((REPORT / "history.json").read_text(encoding="utf-8"))
    onset = overfit_start(history[cfg["name"]])
    onset_text = (f'Pirmā iespējamās pārmācīšanās pazīme izvēlētajam modelim parādās {onset}. epohā.'
                  if onset else "Izvēlētajam modelim divu secīgu epohu pārmācīšanās pazīme neparādījās.")
    result = dict(accuracy=float(np.mean(truth == pred)), macro_f1=metrics["macro avg"]["f1-score"],
                  images=len(test), correct=int((truth == pred).sum()), model=cfg["name"], overfit_epoch=onset,
                  confusion_pairs=pairs, filters=filters_caption, errors=errors)
    atomic_json(REPORT / "test_results.json", result)
    pair_text = ", ".join(f'«{p["a"]}» un «{p["b"]}» ({p["ab"]+p["ba"]})' for p in pairs)
    captions = [f'{onset_text} Pēc zemākā validācijas zuduma saglabāta {cfg["best_epoch"]}. epoha (skat. 3. att.).',
                classes_caption, f'Visaugstākā validācijas precizitāte ir variantam «{cfg["name"]}» '
                f'({cfg["val_accuracy"]:.2%}). Testa kadri vērtēti pēc šīs izvēles.',
                gallery_caption, f'Biežāk sajauktie klašu pāri, skaitot abus virzienus kopā, ir {pair_text}. '
                'Klašu numuri atšifrēti galerijā (skat. 2. att.).', filters_caption,
                'Šiem trim nepareizajiem minējumiem softmax piešķīra vislielāko pārliecību visā testa kopā. '
                'Katra piemēra virsrakstā vispirms norādīta īstā zīme, aiz bultas modeļa atbilde.']
    write_report(result, experiments, captions)
    print(f"Testa accuracy {result['accuracy']:.2%}, macro F1 {result['macro_f1']:.4f}. Atskaite: {REPORT/'report.html'}")


if __name__ == "__main__":
    main()
