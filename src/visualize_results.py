import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


ALGORITHMS = ("Q-learning", "SARSA", "Random")
OUTCOMES = ("wins", "losses", "pushes")
COLORS = {
    "Q-learning": "#2878b5",
    "SARSA": "#e07a1f",
    "Random": "#4c956c",
}


def parse_args():
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Plot blackjack learning curves and experiment results."
    )
    parser.add_argument(
        "--learning-curves",
        type=Path,
        default=project_root / "data" / "learning_curves.csv",
        help="Learning-curve CSV path.",
    )
    parser.add_argument(
        "--experiment-results",
        type=Path,
        default=project_root / "data" / "experiment_results.csv",
        help="Experiment-results CSV path.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=project_root / "data" / "plots",
        help="Directory for generated PNG charts.",
    )
    return parser.parse_args()


def read_csv(path, required_columns):
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        missing_columns = set(required_columns) - set(reader.fieldnames or ())
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(f"{path} is missing required columns: {missing}")
        rows = list(reader)

    if not rows:
        raise ValueError(f"{path} contains no data rows")
    return rows


def outcome_rates(row):
    counts = np.array([int(row[outcome]) for outcome in OUTCOMES], dtype=float)
    total = counts.sum()
    if total <= 0:
        raise ValueError("Each result row must contain at least one game")
    return counts / total * 100


def require_algorithms(rows, path):
    present = {row["algorithm"] for row in rows}
    missing = set(ALGORITHMS) - present
    if missing:
        raise ValueError(
            f"{path} is missing algorithms: {', '.join(sorted(missing))}"
        )


def summarize(values):
    values = np.asarray(values, dtype=float)
    mean = values.mean(axis=0)
    std = values.std(axis=0, ddof=1) if len(values) > 1 else np.zeros_like(mean)
    return mean, std


def plot_learning_curves(rows, output_path):
    require_algorithms(rows, "Learning-curve CSV")
    grouped = {algorithm: {} for algorithm in ALGORITHMS}

    for row in rows:
        algorithm = row["algorithm"]
        if algorithm not in grouped:
            continue
        episode = int(row["episode"])
        grouped[algorithm].setdefault(episode, []).append(outcome_rates(row))

    episode_sets = {
        algorithm: set(episodes)
        for algorithm, episodes in grouped.items()
    }
    if len({tuple(sorted(episodes)) for episodes in episode_sets.values()}) != 1:
        raise ValueError("Algorithms must have matching episode checkpoints")

    episodes = np.array(sorted(next(iter(episode_sets.values()))))
    figure, axes = plt.subplots(3, 1, figsize=(10, 11), sharex=True)

    for outcome_index, (axis, outcome) in enumerate(zip(axes, OUTCOMES)):
        panel_means = []
        panel_deviations = []
        for algorithm in ALGORITHMS:
            means = []
            deviations = []
            for episode in episodes:
                mean, std = summarize(grouped[algorithm][int(episode)])
                means.append(mean[outcome_index])
                deviations.append(std[outcome_index])

            means = np.asarray(means)
            deviations = np.asarray(deviations)
            panel_means.extend(means)
            panel_deviations.extend(deviations)
            color = COLORS[algorithm]
            axis.plot(
                episodes,
                means,
                marker="o",
                markersize=3,
                color=color,
                label=algorithm,
            )
            axis.fill_between(
                episodes,
                np.maximum(means - deviations, 0),
                np.minimum(means + deviations, 100),
                color=color,
                alpha=0.16,
                linewidth=0,
            )

        axis.set_ylabel(f"{outcome.capitalize()} (%)")
        lower = min(panel_means) - max(panel_deviations)
        upper = max(panel_means) + max(panel_deviations)
        padding = max((upper - lower) * 0.15, 1.0)
        axis.set_ylim(max(0, lower - padding), min(100, upper + padding))
        axis.grid(True, alpha=0.25)
        axis.legend(loc="best")

    axes[-1].set_xlabel("Training episode")
    figure.suptitle("Blackjack learning curves by outcome rate")
    figure.tight_layout(rect=(0, 0, 1, 0.97))
    figure.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def plot_experiment_results(rows, output_path):
    require_algorithms(rows, "Experiment-results CSV")
    rewards = {algorithm: [] for algorithm in ALGORITHMS}

    for row in rows:
        algorithm = row["algorithm"]
        if algorithm not in rewards:
            continue
        rewards[algorithm].append(float(row["average_reward"]))

    figure, reward_axis = plt.subplots(figsize=(8, 5.5))

    reward_means = []
    reward_stds = []
    for algorithm in ALGORITHMS:
        mean, std = summarize(rewards[algorithm])
        reward_means.append(mean)
        reward_stds.append(std)

    reward_positions = np.arange(len(ALGORITHMS))
    reward_axis.bar(
        reward_positions,
        reward_means,
        yerr=reward_stds,
        capsize=4,
        color=[COLORS[algorithm] for algorithm in ALGORITHMS],
    )
    reward_axis.axhline(0, color="#555555", linewidth=0.8)
    reward_axis.set_xticks(reward_positions, ALGORITHMS)
    reward_axis.set_ylabel("Average reward per game")
    reward_axis.set_title("Average reward (mean ± SD)")
    reward_lower = min(
        mean - std for mean, std in zip(reward_means, reward_stds)
    )
    reward_upper = max(
        mean + std for mean, std in zip(reward_means, reward_stds)
    )
    reward_padding = max((reward_upper - reward_lower) * 0.1, 0.02)
    reward_axis.set_ylim(
        reward_lower - reward_padding,
        max(0, reward_upper) + reward_padding,
    )
    reward_axis.grid(axis="y", alpha=0.25)

    figure.suptitle("Blackjack experiment average reward")
    figure.tight_layout()
    figure.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def main():
    args = parse_args()
    learning_rows = read_csv(
        args.learning_curves,
        ("algorithm", "episode", *OUTCOMES),
    )
    experiment_rows = read_csv(
        args.experiment_results,
        ("algorithm", "average_reward"),
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    learning_output = args.output_dir / "learning_curve_rates.png"
    experiment_output = args.output_dir / "experiment_results.png"

    plot_learning_curves(learning_rows, learning_output)
    plot_experiment_results(experiment_rows, experiment_output)

    print(f"Saved learning curves to {learning_output.resolve()}")
    print(f"Saved experiment results to {experiment_output.resolve()}")


if __name__ == "__main__":
    main()
