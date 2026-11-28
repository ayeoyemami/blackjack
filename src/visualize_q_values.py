import argparse
import random
from pathlib import Path
from time import perf_counter

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.cm import ScalarMappable

from Card import Rank
from Game import Game
from RLAgents import QLearningAgent, SARSAAgent
from State import State


RANKS = (
    Rank.Ace,
    Rank.Two,
    Rank.Three,
    Rank.Four,
    Rank.Five,
    Rank.Six,
    Rank.Seven,
    Rank.Eight,
    Rank.Nine,
    Rank.Ten,
    Rank.Jack,
    Rank.Queen,
    Rank.King,
)
RANK_LABELS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
HAND_SCORES = tuple(range(4, 22))
ACTIONS = ("hit", "stand")


def parse_args():
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Train a blackjack RL agent and animate its state-action Q-values."
    )
    parser.add_argument(
        "--algorithm",
        choices=("sarsa", "qlearning"),
        default="sarsa",
        help="Learning algorithm to visualize (default: sarsa).",
    )
    parser.add_argument(
        "--episodes",
        type=int,
        default=5000,
        help="Number of training games (default: 5000).",
    )
    parser.add_argument(
        "--snapshot-interval",
        type=int,
        default=50,
        help="Capture a frame every N episodes (default: 50).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for repeatable training (default: 42).",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=5,
        help="GIF playback speed in frames per second (default: 5).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=100,
        help="GIF resolution in dots per inch (default: 100).",
    )
    default_output = project_root / "data" / "sarsa_q_values.gif"
    parser.add_argument(
        "--output",
        type=Path,
        default=default_output,
        help=f"GIF output path (default: {default_output}).",
    )
    args = parser.parse_args()

    if args.episodes < 1:
        parser.error("--episodes must be at least 1")
    if args.snapshot_interval < 1:
        parser.error("--snapshot-interval must be at least 1")
    if args.fps < 1:
        parser.error("--fps must be at least 1")
    if args.dpi < 1:
        parser.error("--dpi must be at least 1")

    return args


def reset_episode_state(agent):
    if isinstance(agent, SARSAAgent):
        agent.next_state = None
        agent.next_action = None


def train_and_capture(agent, episodes, snapshot_interval):
    snapshots = []
    agent.training = True
    agent.epsilon = 0.1
    progress_interval = max(episodes // 10, 1)

    for episode in range(1, episodes + 1):
        reset_episode_state(agent)
        Game(agent, lambda message: None).run()

        if episode % snapshot_interval == 0 or episode == episodes:
            snapshots.append((episode, agent.q_table.copy()))

        if episode % progress_interval == 0 or episode == episodes:
            print(f"Trained {episode}/{episodes} episodes")

    return snapshots


def make_value_grid(q_table, has_high_ace, action):
    values = np.full((len(HAND_SCORES), len(RANKS)), np.nan, dtype=float)

    for row, hand_score in enumerate(HAND_SCORES):
        for column, upcard_rank in enumerate(RANKS):
            state = State(hand_score, upcard_rank, has_high_ace)
            value = q_table.get((state, action))
            if value is not None:
                values[row, column] = value

    return np.ma.masked_invalid(values)


def save_animation(snapshots, algorithm, output_path, fps, dpi):
    cmap = LinearSegmentedColormap.from_list(
        "blue_neutral_amber",
        ("#2166ac", "#f7f7f7", "#d98c00"),
    )
    cmap.set_bad("#d9d9d9")
    normalization = Normalize(vmin=-1, vmax=1)

    figure, axes = plt.subplots(2, 2, figsize=(13, 9), sharex=True, sharey=True)
    images = {}

    for row, has_high_ace in enumerate((False, True)):
        for column, action in enumerate(ACTIONS):
            axis = axes[row, column]
            initial_values = make_value_grid(
                snapshots[0][1], has_high_ace, action
            )
            image = axis.imshow(
                initial_values,
                cmap=cmap,
                norm=normalization,
                aspect="auto",
                origin="lower",
            )
            images[(has_high_ace, action)] = image

            axis.set_title(f"{'High Ace' if has_high_ace else 'No High Ace'} - {action}")
            axis.set_xticks(np.arange(len(RANKS)))
            axis.set_xticklabels(RANK_LABELS)
            axis.set_yticks(np.arange(len(HAND_SCORES)))
            axis.set_yticklabels(HAND_SCORES)
            axis.set_xticks(np.arange(-0.5, len(RANKS), 1), minor=True)
            axis.set_yticks(np.arange(-0.5, len(HAND_SCORES), 1), minor=True)
            axis.grid(which="minor", color="white", linewidth=0.5)
            axis.tick_params(which="minor", bottom=False, left=False)

    figure.supxlabel("Dealer Upcard", y=0.035)
    figure.supylabel("Player Hand Score")
    title = figure.suptitle("")
    figure.text(
        0.5,
        0.01,
        "Gray = state-action pair not visited yet",
        ha="center",
        color="#555555",
    )
    figure.subplots_adjust(
        left=0.08,
        bottom=0.09,
        right=0.84,
        top=0.90,
        wspace=0.14,
        hspace=0.20,
    )
    colorbar_axis = figure.add_axes((0.89, 0.15, 0.025, 0.70))
    colorbar = figure.colorbar(
        ScalarMappable(norm=normalization, cmap=cmap),
        cax=colorbar_axis,
        ticks=(-1, -0.5, 0, 0.5, 1),
    )
    colorbar.set_label("Expected discounted return (Q)")

    def update(frame_index):
        episode, q_table = snapshots[frame_index]
        for (has_high_ace, action), image in images.items():
            image.set_data(make_value_grid(q_table, has_high_ace, action))
        title.set_text(f"{algorithm} Q-values after episode {episode}")
        return (*images.values(), title)

    animation = FuncAnimation(
        figure,
        update,
        frames=len(snapshots),
        interval=1000 / fps,
        blit=False,
        repeat=True,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    width = round(figure.get_figwidth() * dpi)
    height = round(figure.get_figheight() * dpi)
    print(
        f"Rendering and encoding {len(snapshots)} frames "
        f"at {width}x{height} pixels...",
        flush=True,
    )

    def report_progress(current_frame, total_frames):
        total = total_frames or len(snapshots)
        completed = min(current_frame + 1, total)
        bar_width = 30
        filled = round(bar_width * completed / total)
        bar = "#" * filled + "-" * (bar_width - filled)
        percent = 100 * completed / total
        print(
            f"\rFrames: [{bar}] {completed}/{total} ({percent:3.0f}%)",
            end="",
            flush=True,
        )

    save_started = perf_counter()
    animation.save(
        output_path,
        writer=PillowWriter(fps=fps),
        dpi=dpi,
        progress_callback=report_progress,
    )
    print()
    print(f"GIF encoding took {perf_counter() - save_started:.1f} seconds")
    plt.close(figure)


def main():
    args = parse_args()
    random.seed(args.seed)

    agent_class = SARSAAgent if args.algorithm == "sarsa" else QLearningAgent
    agent = agent_class()
    snapshots = train_and_capture(
        agent,
        args.episodes,
        args.snapshot_interval,
    )

    output_path = args.output.resolve()
    save_animation(
        snapshots,
        args.algorithm.upper(),
        output_path,
        args.fps,
        args.dpi,
    )
    print(f"Saved Q-value animation to {output_path}")


if __name__ == "__main__":
    main()
