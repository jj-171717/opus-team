# expenses

Summarises a CSV of expenses with the columns `date,category,amount,note`.

```sh
python3 -m expenses spending.csv
```

Totals are listed by category, largest first.

Run the tests with `python3 -m unittest discover -s tests`.
