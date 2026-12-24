Write a script `words.py` that is run like this:

    python words.py story.txt

It prints the 3 most common words in the file, one per line, as the word, a colon, a space, and the count, for example `the: 4`.

- Ignore uppercase and lowercase differences, and print words in lowercase.
- Remove the punctuation characters `. , ! ? ; : "` from words.
- Words with equal counts are printed in alphabetical order.
- If the file does not exist, print `File not found` and exit with code 1.
