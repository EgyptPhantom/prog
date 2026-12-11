"""Pilnais treniņš. Modeli izvēlas tikai pēc validācijas kopas."""
import json
from common import *

# Bāzes modelis un trīs pakāpeniski uzlabojumi.
CONFIGS = [
    ('Bāzes CNN', False, False, False, 10),
    ('BatchNorm', True, False, False, 10),
    ('BatchNorm + Dropout', True, True, False, 10),
    ('BatchNorm + Dropout + augmentācija', True, True, True, 18),
]


def main():
    full, _ = get_gtsrb_data()
    train, val = split_train_val(full)
    print(f'Ielādē {len(train)} treniņa un {len(val)} validācijas attēlus. Ierīce: {DEVICE}', flush=True)
    tr, va = read_images(train), read_images(val)
    val_loader = loader(va, batch=256)
    experiments = []
    best = -1
    for name, bn, drop, aug, epochs in CONFIGS:
        seed_all()
        model = CNN(bn, drop).to(DEVICE)
        opt = torch.optim.Adam(model.parameters(), lr=.001)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=.0001)
        train_loader = loader(tr, True)
        run = {'name': name, 'bn': bn, 'dropout': drop, 'augmentation': aug, 'history': []}
        local_best = -1
        print('\nEksperiments:', name, flush=True)
        for i in range(epochs):
            tl, ta = epoch(model, train_loader, opt, aug)
            vl, v = epoch(model, val_loader)
            scheduler.step()
            run['history'].append({'train_loss':tl, 'train_accuracy':ta, 'val_loss':vl, 'val_accuracy':v})
            if v > local_best:
                local_best = v
                run['best_epoch'] = i+1
                run['best_val_accuracy'] = v
            if v > best:
                best = v
                torch.save({'bn':bn, 'dropout':drop, 'name':name, 'epoch':i+1,
                            'state':{k:t.detach().cpu() for k,t in model.state_dict().items()}}, HERE/'best.pt')
            print(f'Epoha {i+1}/{epochs}: loss={tl:.3f}, train={ta:.2%}, val={v:.2%}', flush=True)
        experiments.append(run)
        (HERE/'history.json').write_text(json.dumps(experiments, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Labākā validācijas precizitāte: {best:.2%}. Tagad palaid evaluate.py.', flush=True)


if __name__ == '__main__':
    main()
