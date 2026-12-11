"""Ātra demonstrācija ar katru astoto treniņa attēlu."""
import matplotlib.pyplot as plt
from common import *


def main():
    seed_all()
    plt.ion()
    fig = plt.figure(figsize=(11, 7))
    fig.suptitle('Ceļa zīmju atpazīšana – datu ielāde')
    plt.show(block=False)
    plt.pause(.1)
    full, _ = get_gtsrb_data()
    train, val = split_train_val(full)
    tr = read_images(train.iloc[::8])
    va = read_images(val.iloc[::8])
    preview = read_images(val.sample(9, random_state=SEED))
    model = CNN(bn=True).to(DEVICE)
    opt = torch.optim.Adam(model.parameters(), lr=.002)
    train_loader, val_loader = loader(tr, True), loader(va)
    history = []
    for i in range(3):
        tl, ta = epoch(model, train_loader, opt)
        vl, va_acc = epoch(model, val_loader)
        history.append((tl, ta, vl, va_acc))
        prob = predict(model, preview)
        if not plt.fignum_exists(fig.number):
            return
        fig.clear()
        fig.suptitle(f'Ātrais treniņš – epoha {i+1}/3 | {DEVICE}')
        gs = fig.add_gridspec(3, 5)
        h = np.asarray(history)
        steps = np.arange(1, len(h)+1)
        ax = fig.add_subplot(gs[:2, :2]); ax.plot(steps,h[:,0], 'o-',label='Treniņš'); ax.plot(steps,h[:,2], 'o-',label='Validācija'); ax.set_title('Loss'); ax.legend()
        ax = fig.add_subplot(gs[2, :2]); ax.plot(steps,h[:,1], 'o-',label='Treniņš'); ax.plot(steps,h[:,3], 'o-',label='Validācija'); ax.set_title('Accuracy'); ax.set_ylim(0,1); ax.legend(fontsize=8)
        for j in range(9):
            ax = fig.add_subplot(gs[j//3, 2+j%3]); ax.imshow(preview[0][j].permute(1,2,0)); pred=int(prob[j].argmax()); truth=int(preview[1][j]); ax.set_title(f'{pred}: {prob[j,pred]:.0%}\nPatiesā: {truth}',fontsize=9); ax.set_xticks([]); ax.set_yticks([])
            for spine in ax.spines.values(): spine.set_color('green' if pred==truth else 'red'); spine.set_linewidth(3)
        fig.tight_layout(); fig.canvas.draw_idle(); plt.pause(.1)
        print(f'Epoha {i+1}: validācijas accuracy {va_acc:.2%}', flush=True)
    plt.ioff(); plt.show()


if __name__ == '__main__':
    main()
