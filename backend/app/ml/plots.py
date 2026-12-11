import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot_experiment(
    directory,
    values,
    target,
    train_index,
    test_index,
    actual,
    predictions,
    comparison,
    label,
    unit="µg/m³",
):
    directory.mkdir(parents=True, exist_ok=True)
    train = values.reindex(train_index)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    axes[0].hist(train[target].dropna(), bins=35, color="#0891b2")
    axes[0].set(
        xlabel=f"{target} ({unit})",
        ylabel="Hourly sample count",
        title="Training distribution",
    )
    axes[1].plot(train.index, train[target], linewidth=0.5, color="#059669")
    axes[1].set(xlabel="UTC time", ylabel=f"{target} ({unit})", title="Training history")
    fig.suptitle(label)
    axes[1].tick_params(axis="x", labelrotation=20)
    fig.tight_layout()
    fig.savefig(directory / "training_eda.png", dpi=150)
    plt.close(fig)
    corr = train.corr(numeric_only=True)
    fig, ax = plt.subplots(figsize=(8, 7))
    im = ax.imshow(corr.to_numpy(), vmin=-1, vmax=1, cmap="coolwarm")
    ax.set_xticks(range(len(corr)), corr.columns, rotation=60, ha="right")
    ax.set_yticks(range(len(corr)), corr.index)
    ax.set_title("Training-only descriptive correlations")
    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(directory / "training_correlations.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(2, 1, figsize=(12, 7))
    axes[0].plot(test_index, actual, label="Held-out target", color="black", linewidth=1)
    for algorithm, predicted in predictions.items():
        axes[0].plot(test_index, predicted, label=algorithm, linewidth=0.8, alpha=0.8)
        axes[1].hist(np.asarray(predicted) - actual, bins=30, alpha=0.4, label=algorithm)
    axes[0].set(
        xlabel="Target time (UTC)",
        ylabel=f"{target} ({unit})",
        title="Held-out actual versus predicted",
    )
    axes[1].set(
        xlabel=f"Prediction error ({unit})", ylabel="Count", title="Held-out error distribution"
    )
    for ax in axes:
        ax.legend(fontsize=8)
    fig.suptitle(label)
    axes[0].tick_params(axis="x", labelrotation=20, labelbottom=True)
    fig.tight_layout()
    fig.savefig(directory / "heldout_predictions.png", dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4))
    names = list(comparison)
    ax.bar(names, [comparison[name]["validation"]["mae"] for name in names], color="#0891b2")
    ax.set(ylabel=f"Validation MAE ({unit})", title="Model selection uses validation only")
    ax.tick_params(axis="x", rotation=20)
    fig.tight_layout()
    fig.savefig(directory / "model_comparison.png", dpi=150)
    plt.close(fig)
