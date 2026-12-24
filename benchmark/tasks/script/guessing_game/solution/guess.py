import sys

secret = int(sys.argv[1])
count = 0
while True:
    try:
        guess = int(input())
    except ValueError:
        print("Not a number")
        continue
    count += 1
    if guess < secret:
        print("Too low")
    elif guess > secret:
        print("Too high")
    else:
        print(f"Correct! Guesses: {count}")
        break
