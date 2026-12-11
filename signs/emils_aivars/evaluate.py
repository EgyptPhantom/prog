"""Gala vērtējums un automātiska HTML atskaite."""
import json
from html import escape
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from common import *

REPORT = HERE/'report'


def save(fig, filename):
    fig.tight_layout()
    fig.savefig(REPORT/filename, dpi=125, bbox_inches='tight')
    plt.close(fig)


def main():
    seed_all()
    REPORT.mkdir(exist_ok=True)
    history = json.loads((HERE/'history.json').read_text(encoding='utf-8'))
    checkpoint = torch.load(HERE/'best.pt', map_location='cpu', weights_only=True)
    model = CNN(checkpoint['bn'], checkpoint['dropout']).to(DEVICE)
    model.load_state_dict(checkpoint['state']); model.eval()
    train, test = get_gtsrb_data()
    data = read_images(test)
    probs = predict(model, data)
    true = data[1].numpy(); pred = probs.argmax(1)
    acc = accuracy_score(true, pred); f1 = f1_score(true, pred, average='macro')
    print(f'Testa accuracy: {acc:.2%}; macro F1: {f1:.4f}')
    figures = []

    def register(file, title, caption):
        figures.append((file, title, caption))

    fig, axes = plt.subplots(9, 10, figsize=(15, 13))
    for ax in axes.flat: ax.axis('off')
    for k in range(43):
        rows = train[train.ClassId==k].sample(2, random_state=SEED)
        for j, row in enumerate(rows.itertuples()):
            ax=axes.flat[2*k+j]
            with Image.open(DATA_DIR/row.Path) as im: ax.imshow(im.convert('RGB'))
            ax.set_title(str(k), fontsize=9)
    save(fig,'klases.png'); register('klases.png','Klašu piemēri','Divi treniņa attēli no katras klases parāda atšķirīgu fonu, izmēru un apgaismojumu.')
    counts=train.ClassId.value_counts().sort_index()
    fig,ax=plt.subplots(figsize=(11,4)); ax.bar(counts.index,counts.values); ax.set(xlabel='Klase',ylabel='Attēlu skaits'); ax.set_xticks(range(43)); ax.tick_params(axis='x',labelsize=7)
    save(fig,'skaits.png'); register('skaits.png','Klašu sadalījums',f'Klasēs ir no {counts.min()} līdz {counts.max()} attēliem. Tādēļ papildus accuracy izmantoju macro F1.')

    run=next(r for r in history if r['name']==checkpoint['name']); h=run['history']; steps=range(1,len(h)+1)
    best_loss_ep=int(np.argmin([r['val_loss'] for r in h]))+1
    later = [i+1 for i in range(best_loss_ep, len(h)) if h[i]['val_loss']>h[best_loss_ep-1]['val_loss'] and h[i]['train_loss']<h[best_loss_ep-1]['train_loss']]
    overfit = f'Iespējama pārmācīšanās pēc {best_loss_ep}. epohas: validācijas loss vēlāk pieaug, kamēr treniņa loss krītas.' if later else 'Pēc loss līknēm nav konstatēta skaidra pārmācīšanās pazīme ar šo vienkāršo kritēriju.'
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for ax,metric in zip(axes,['loss','accuracy']):
        ax.plot(steps,[r['train_'+metric] for r in h],label='Treniņš'); ax.plot(steps,[r['val_'+metric] for r in h],label='Validācija'); ax.axvline(checkpoint['epoch'],ls='--',color='gray',label='Izvēlētā epoha'); ax.set(xlabel='Epoha',title=metric); ax.legend()
    if later: axes[0].axvline(best_loss_ep,color='orange',ls=':',label='Min. val loss'); axes[0].legend()
    save(fig,'liknes.png'); register('liknes.png','Treniņa līknes',overfit)

    fig,ax=plt.subplots(figsize=(9,4)); ax.barh([r['name'] for r in history],[r['best_val_accuracy']*100 for r in history]); ax.set(xlabel='Labākā validācijas accuracy (%)',xlim=(0,100))
    save(fig,'eksperimenti.png'); register('eksperimenti.png','Eksperimentu salīdzinājums',f"Pēc validācijas precizitātes izvēlēts {checkpoint['name']} ({run['best_val_accuracy']:.2%}).")

    # Iekļauj nejaušus, tumšus, mazus un kļūdaini atpazītus testa attēlus.
    rng=np.random.default_rng(SEED); chosen=list(rng.choice(len(true),6,replace=False)); brightness=data[0].mean((1,2,3)).numpy()
    for i in [int(brightness.argmin()),int((test.Width*test.Height).to_numpy().argmin())]:
        if i not in chosen: chosen.append(i)
    wrong=np.flatnonzero(pred!=true)
    wrong=wrong[np.argsort(-probs[wrong,pred[wrong]])]
    if len(wrong) and int(wrong[0]) not in chosen: chosen.append(int(wrong[0]))
    for i in rng.permutation(len(true)):
        if len(chosen)>=9: break
        if int(i) not in chosen: chosen.append(int(i))
    fig,axes=plt.subplots(3,3,figsize=(12,9))
    for ax,i in zip(axes.flat,chosen[:9]):
        ax.imshow(data[0][i].permute(1,2,0)); top=np.argsort(probs[i])[-2:][::-1]
        ax.set_title(f'Patiesā: {CLASS_NAMES[true[i]]}',fontsize=9); ax.set_xlabel('\n'.join(f'{CLASS_NAMES[k]}: {probs[i,k]:.0%}' for k in top),fontsize=8); ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values(): sp.set_color('green' if pred[i]==true[i] else 'red'); sp.set_linewidth(3)
    save(fig,'minējumi.png'); register('minējumi.png','Testa zīmju minējumi','Zaļais rāmis nozīmē pareizu minējumu, sarkanais – nepareizu. Zem katra attēla ir divas ticamākās klases.')

    cm=confusion_matrix(true,pred,labels=list(range(43))); off=cm.copy(); np.fill_diagonal(off,0); pairs=[]
    for idx in np.argsort(off.ravel())[::-1][:3]:
        a,b=np.unravel_index(idx,off.shape)
        if off[a,b]: pairs.append(f'{CLASS_NAMES[a]} → {CLASS_NAMES[b]} ({off[a,b]})')
    fig,ax=plt.subplots(figsize=(10,9)); im=ax.imshow(cm,cmap='Blues'); ax.set(xlabel='Prognozētā klase',ylabel='Patiesā klase'); ax.set_xticks(range(43)); ax.set_yticks(range(43)); ax.tick_params(labelsize=7); fig.colorbar(im,ax=ax)
    save(fig,'kludu_matrica.png'); register('kludu_matrica.png','Kļūdu matrica','Biežākie sajaukumi: '+('; '.join(pairs) if pairs else 'nav kļūdu')+'.')

    idx=int(chosen[0]); sample=data[0][idx:idx+1].to(DEVICE)
    with torch.no_grad(): fmap=model.features[0](sample)[0].cpu().numpy()
    fig,axes=plt.subplots(3,3,figsize=(8,8)); axes.flat[0].imshow(sample[0].cpu().permute(1,2,0)); axes.flat[0].set_title('Ievades attēls')
    for j in range(8): axes.flat[j+1].imshow(fmap[j],cmap='gray'); axes.flat[j+1].set_title(f'Filtrs {j+1}')
    for ax in axes.flat: ax.axis('off')
    save(fig,'filtri.png'); register('filtri.png','Pirmā konvolūcijas slāņa filtri','Gaiši un tumši apgabali parāda filtru aktivizāciju. Konkrēto filtru reakcija jānovērtē pēc attēla apskates.')

    errors=[]
    fig,axes=plt.subplots(1,3,figsize=(12,4))
    for ax in axes: ax.axis('off')
    for j,i in enumerate(wrong[:3]):
        ax=axes[j]; ax.imshow(data[0][i].permute(1,2,0)); ax.set_title(f'{CLASS_NAMES[true[i]]} →\n{CLASS_NAMES[pred[i]]}\n{probs[i,pred[i]]:.1%}',fontsize=10)
        errors.append(f"{j+1}. {test.iloc[i]['Path']}: patiesā {CLASS_NAMES[true[i]]}, prognoze {CLASS_NAMES[pred[i]]}, pārliecība {probs[i,pred[i]]:.1%}. Iemesls: [papildināt pēc attēla apskates].")
    save(fig,'kludu_piemeri.png'); register('kludu_piemeri.png','Trīs pārliecinošākās kļūdas','Atlasītas kļūdas ar lielāko prognozētās klases varbūtību. Attēlu iemesli jāpārbauda vizuāli.')

    table='| Modelis | Labākā epoha | Validācijas accuracy |\n|---|---:|---:|\n'+'\n'.join(f"| {r['name']} | {r['best_epoch']} | {r['best_val_accuracy']:.2%} |" for r in history)
    summary=f"Izvēlētais modelis: {checkpoint['name']}, epoha {checkpoint['epoch']}. Testa accuracy: {acc:.2%}, macro F1: {f1:.4f}."
    readme=f'''# Ceļa zīmju atpazīšana – Emīls Aivars

Attēli pārveidoti uz 32×32 pikseļiem, vērtības normalizētas uz [0,1]. Dati sadalīti pa sērijām ar seed=42. CNN apmācīts no nulles. Uzlabojumi: BatchNorm, Dropout un nelielas attēlu nobīdes/spilgtuma izmaiņas. Testa dati izmantoti tikai gala novērtējumā.

## Eksperimenti
{table}

## Rezultāts
{summary}

{overfit}

Biežākie sajaukumi: {'; '.join(pairs)} (skat. 6. att.).

## Kļūdu analīze (skat. 8. att.)
'''+ '\n\n'.join(errors)+'''\n\n## Atskaite\n[HTML atskaite](report/report.html)\n\n## Palaišana\n```bash\npython signs/emils_aivars/live.py\npython signs/emils_aivars/train.py\npython signs/emils_aivars/evaluate.py\n```\n'''
    (HERE/'README.md').write_text(readme,encoding='utf-8')
    toc=''.join(f'<li><a href="#f{i}">{i}. {escape(title)}</a></li>' for i,(_,title,_) in enumerate(figures,1))
    content=''.join(f'<section id="f{i}"><h2>{i}. att. {escape(title)}</h2><img src="{escape(file)}" alt="{escape(title)}"><p>{escape(caption)}</p></section>' for i,(file,title,caption) in enumerate(figures,1))
    table_html='<table><tr><th>Modelis</th><th>Epoha</th><th>Validācijas accuracy</th></tr>'+''.join(f"<tr><td>{escape(r['name'])}</td><td>{r['best_epoch']}</td><td>{r['best_val_accuracy']:.2%}</td></tr>" for r in history)+'</table>'
    html=f'''<!doctype html><html lang="lv"><head><meta charset="utf-8"><title>Ceļa zīmju atskaite</title><style>body{{font:16px/1.5 system-ui;max-width:1000px;margin:35px auto;padding:0 20px;color:#243444}}img{{max-width:100%;height:auto}}section{{border-top:1px solid #ddd;margin-top:25px}}td,th{{border:1px solid #ddd;padding:8px}}table{{border-collapse:collapse}}</style></head><body><h1>Ceļa zīmju atpazīšana</h1><p>Emīls Aivars | GTSRB | 43 klases</p><p>{escape(summary)} Skat. 3., 4. un 6. att.</p><h2>Satura rādītājs</h2><ol>{toc}</ol><h2>Eksperimentu tabula</h2>{table_html}{content}<h2>Kļūdu analīze (8. att.)</h2><p>{'</p><p>'.join(escape(s) for s in errors)}</p></body></html>'''
    (REPORT/'report.html').write_text(html,encoding='utf-8')
    print('Atskaite:',REPORT/'report.html'); print('Pārbaudi filtru attēlus un papildini trīs kļūdu skaidrojumus.')


if __name__ == '__main__':
    main()
