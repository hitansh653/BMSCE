
# Tic-Tac-Toe Game in Python

def print_board(board):
    print("\n")
    for i in range(3):
        print(" " + " | ".join(board[i]))
        if i < 2:
            print("---+---+---")
    print("\n")


def check_winner(board, player):

    # Check rows
    for row in board:
        if all(cell == player for cell in row):
            return True

    # Check columns
    for col in range(3):
        if all(board[row][col] == player for row in range(3)):
            return True

    # Check diagonals
    if all(board[i][i] == player for i in range(3)):
        return True

    if all(board[i][2-i] == player for i in range(3)):
        return True

    return False


def tic_tac_toe():

    board = [[" " for _ in range(3)] for _ in range(3)]
    player = "X"

    print("Welcome to Tic-Tac-Toe!")
    print("Enter row and column numbers from 1 to 3.")

    for turn in range(9):

        print_board(board)

        print("Player", player, "turn")

        try:
            row = int(input("Enter row (1-3): ")) - 1
            col = int(input("Enter column (1-3): ")) - 1
        except ValueError:
            print("Invalid input! Enter numbers only.")
            continue

        # Validate position
        if row not in range(3) or col not in range(3):
            print("Invalid position! Try again.")
            continue

        if board[row][col] != " ":
            print("Cell already occupied! Try again.")
            continue

        # Place player's mark
        board[row][col] = player

        # Check winner
        if check_winner(board, player):
            print_board(board)
            print("Congratulations! Player", player, "wins!")
            return

        # Switch player
        player = "O" if player == "X" else "X"

    print_board(board)
    print("Game Draw!")


# Start the game
tic_tac_toe()
