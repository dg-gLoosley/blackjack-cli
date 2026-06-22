"""A polished command-line Blackjack game.

Features:
- Card, hand, and game-stat models with type hints
- Bankroll and validated betting flow
- 3:2 natural blackjack payout
- Dealer AI that stands on all 17s
- Session summary with win/loss stats
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from enum import Enum


SUITS = ("Hearts", "Diamonds", "Clubs", "Spades")
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
FACE_VALUES = {"J": 10, "Q": 10, "K": 10}

STARTING_BANKROLL = 1_000
MIN_BET = 10
DEALER_STAND_VALUE = 17
DEALER_REVEAL_PAUSE_SECONDS = 1.2
DEALER_DRAW_PAUSE_SECONDS = 1.4
DEALER_RESULT_PAUSE_SECONDS = 1.0
EXIT_PAUSE_SECONDS = 2.5


class Outcome(Enum):
    """Possible round outcomes."""

    WIN = "win"
    LOSS = "loss"
    PUSH = "push"
    BLACKJACK = "blackjack"


@dataclass(frozen=True)
class Card:
    """A single playing card."""

    rank: str
    suit: str

    @property
    def label(self) -> str:
        return f"{self.rank}{self.suit[0]}"

    def __str__(self) -> str:
        return f"{self.rank} of {self.suit}"


@dataclass
class Hand:
    """A blackjack hand with ace-aware scoring."""

    cards: list[Card] = field(default_factory=list)

    def add(self, card: Card) -> None:
        self.cards.append(card)

    @property
    def value(self) -> int:
        total = 0
        aces = 0

        for card in self.cards:
            if card.rank == "A":
                aces += 1
                total += 11
            elif card.rank in FACE_VALUES:
                total += FACE_VALUES[card.rank]
            else:
                total += int(card.rank)

        while total > 21 and aces:
            total -= 10
            aces -= 1

        return total

    @property
    def is_soft(self) -> bool:
        non_ace_total = 0
        aces = 0

        for card in self.cards:
            if card.rank == "A":
                aces += 1
            elif card.rank in FACE_VALUES:
                non_ace_total += FACE_VALUES[card.rank]
            else:
                non_ace_total += int(card.rank)

        return aces > 0 and non_ace_total + 11 + (aces - 1) <= 21

    @property
    def is_blackjack(self) -> bool:
        return len(self.cards) == 2 and self.value == 21

    @property
    def is_bust(self) -> bool:
        return self.value > 21


@dataclass
class RoundResult:
    outcome: Outcome
    net_change: int
    message: str


@dataclass
class GameStats:
    rounds: int = 0
    wins: int = 0
    losses: int = 0
    pushes: int = 0
    blackjacks: int = 0
    peak_bankroll: int = STARTING_BANKROLL

    def record(self, result: RoundResult, bankroll: int) -> None:
        self.rounds += 1
        self.peak_bankroll = max(self.peak_bankroll, bankroll)

        if result.outcome in (Outcome.WIN, Outcome.BLACKJACK):
            self.wins += 1
        elif result.outcome == Outcome.LOSS:
            self.losses += 1
        else:
            self.pushes += 1

        if result.outcome == Outcome.BLACKJACK:
            self.blackjacks += 1

    @property
    def win_rate(self) -> float:
        if self.rounds == 0:
            return 0.0
        return self.wins / self.rounds * 100


class Deck:
    """A shuffled single deck."""

    def __init__(self) -> None:
        self.cards = [Card(rank, suit) for suit in SUITS for rank in RANKS]
        random.shuffle(self.cards)

    def deal(self) -> Card:
        return self.cards.pop()


def format_card(card: Card | None) -> str:
    if card is None:
        return "[??]"
    return f"[{card.label:^3}]"


def format_hand(name: str, hand: Hand, hide_first: bool = False) -> str:
    visible_cards: list[Card | None] = list(hand.cards)

    if hide_first and visible_cards:
        visible_cards[0] = None

    cards = " ".join(format_card(card) for card in visible_cards)
    value = "" if hide_first else f"= {hand.value}"
    soft_label = " (soft)" if not hide_first and hand.is_soft else ""
    return f"{name:<7} {cards:<35} {value}{soft_label}"


def show_table(dealer: Hand, player: Hand, hide_dealer: bool = False) -> None:
    print("-" * 54)
    print(format_hand("Dealer", dealer, hide_first=hide_dealer))
    print(format_hand("Player", player))
    print("-" * 54)


def ask_bet(bankroll: int) -> int | None:
    minimum_bet = min(MIN_BET, bankroll)

    while True:
        raw_bet = input(
            f"\nBankroll: ${bankroll} | Bet ${minimum_bet}-${bankroll} "
            "or q to cash out: "
        ).strip().lower()

        if raw_bet in {"q", "quit", "cash out"}:
            return None

        try:
            bet = int(raw_bet)
        except ValueError:
            print("Enter a whole-dollar bet, or q to cash out.")
            continue

        if bet < minimum_bet:
            print(f"The minimum bet is ${minimum_bet}.")
            continue

        if bet > bankroll:
            print("You cannot bet more than your bankroll.")
            continue

        return bet


def ask_hit_or_stand() -> str:
    while True:
        choice = input("Hit or stand? (h/s): ").strip().lower()

        if choice in {"h", "hit"}:
            return "hit"

        if choice in {"s", "stand"}:
            return "stand"

        print("Please enter h to hit or s to stand.")


def ask_yes_no(prompt: str) -> bool:
    while True:
        choice = input(prompt).strip().lower()

        if choice in {"y", "yes"}:
            return True

        if choice in {"n", "no"}:
            return False

        print("Please enter y or n.")


def blackjack_payout(bet: int) -> int:
    return bet * 3 // 2


def format_delta(amount: int) -> str:
    if amount > 0:
        return f"+${amount}"

    if amount < 0:
        return f"-${abs(amount)}"

    return "$0"


def settle_natural_blackjack(player: Hand, dealer: Hand, bet: int) -> RoundResult:
    if player.is_blackjack and dealer.is_blackjack:
        return RoundResult(
            Outcome.PUSH,
            0,
            "Both hands have blackjack. Push.",
        )

    if player.is_blackjack:
        payout = blackjack_payout(bet)
        return RoundResult(
            Outcome.BLACKJACK,
            payout,
            f"Natural blackjack! 3:2 payout wins ${payout}.",
        )

    return RoundResult(
        Outcome.LOSS,
        -bet,
        "Dealer has blackjack.",
    )


def settle_standard_round(player: Hand, dealer: Hand, bet: int) -> RoundResult:
    player_total = player.value
    dealer_total = dealer.value

    if player.is_bust:
        return RoundResult(Outcome.LOSS, -bet, "You busted.")

    if dealer.is_bust:
        return RoundResult(Outcome.WIN, bet, "Dealer busted. You win!")

    if player_total > dealer_total:
        return RoundResult(Outcome.WIN, bet, "You beat the dealer.")

    if player_total < dealer_total:
        return RoundResult(Outcome.LOSS, -bet, "Dealer wins the round.")

    return RoundResult(Outcome.PUSH, 0, "Push. Bets are returned.")


def dealer_should_hit(dealer: Hand) -> bool:
    return dealer.value < DEALER_STAND_VALUE


def play_dealer_turn(deck: Deck, dealer: Hand, player: Hand) -> None:
    print("\nDealer reveals.")
    show_table(dealer, player)
    time.sleep(DEALER_REVEAL_PAUSE_SECONDS)

    while dealer_should_hit(dealer):
        print("Dealer hits...")
        time.sleep(DEALER_DRAW_PAUSE_SECONDS)
        drawn_card = deck.deal()
        dealer.add(drawn_card)
        print(f"Dealer draws {drawn_card}.")
        show_table(dealer, player)
        time.sleep(DEALER_REVEAL_PAUSE_SECONDS)

    if not dealer.is_bust:
        print(f"Dealer stands on {dealer.value}.")

    time.sleep(DEALER_RESULT_PAUSE_SECONDS)


def play_round(bankroll: int, stats: GameStats) -> tuple[int, bool]:
    bet = ask_bet(bankroll)

    if bet is None:
        return bankroll, False

    deck = Deck()
    player = Hand()
    dealer = Hand()

    for _ in range(2):
        player.add(deck.deal())
        dealer.add(deck.deal())

    print("\nNew round")
    show_table(dealer, player, hide_dealer=True)

    if player.is_blackjack or dealer.is_blackjack:
        print("\nChecking for blackjack...")
        show_table(dealer, player)
        result = settle_natural_blackjack(player, dealer, bet)
    else:
        while not player.is_bust:
            if ask_hit_or_stand() == "stand":
                break

            drawn_card = deck.deal()
            player.add(drawn_card)
            print(f"\nYou draw {drawn_card}.")
            show_table(dealer, player, hide_dealer=True)

        if player.is_bust:
            show_table(dealer, player)
            result = settle_standard_round(player, dealer, bet)
        else:
            play_dealer_turn(deck, dealer, player)
            result = settle_standard_round(player, dealer, bet)

    bankroll += result.net_change
    stats.record(result, bankroll)

    print(f"\n{result.message} ({format_delta(result.net_change)})")
    print(f"Bankroll: ${bankroll}")

    return bankroll, True


def print_intro() -> None:
    print("=" * 54)
    print("BLACKJACK CLI")
    print("=" * 54)
    print("Beat the dealer without going over 21.")
    print("Dealer stands on all 17s. Natural blackjack pays 3:2.")


def print_summary(bankroll: int, stats: GameStats) -> None:
    net_profit = bankroll - STARTING_BANKROLL

    print("\nSession summary")
    print("-" * 54)
    print(f"Rounds played:   {stats.rounds}")
    print(f"Record:          {stats.wins}W / {stats.losses}L / {stats.pushes}P")
    print(f"Blackjacks:      {stats.blackjacks}")
    print(f"Win rate:        {stats.win_rate:.1f}%")
    print(f"Peak bankroll:   ${stats.peak_bankroll}")
    print(f"Final bankroll:  ${bankroll}")
    print(f"Net result:      {format_delta(net_profit)}")
    print("-" * 54)


def say_goodbye(wait_for_enter: bool = False) -> None:
    print("\nThanks for playing. See you next time!")

    if wait_for_enter:
        try:
            input('Press "Enter" to exit...')
        except EOFError:
            pass
        return

    time.sleep(EXIT_PAUSE_SECONDS)


def main() -> None:
    bankroll = STARTING_BANKROLL
    stats = GameStats(peak_bankroll=bankroll)
    wait_for_enter_on_exit = False

    print_intro()

    while bankroll > 0:
        bankroll, round_played = play_round(bankroll, stats)

        if not round_played:
            wait_for_enter_on_exit = True
            print("\nCashing out...")
            break

        if bankroll <= 0:
            print("\nYou are out of money. Better luck next time.")
            break

        if not ask_yes_no("\nDeal another round? (y/n): "):
            wait_for_enter_on_exit = True
            break

    print_summary(bankroll, stats)
    say_goodbye(wait_for_enter=wait_for_enter_on_exit)


if __name__ == "__main__":
    main()
