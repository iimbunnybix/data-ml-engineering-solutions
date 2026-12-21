# 124 · One customer profile contained the orders of several strangers, because similar names were linked in a chain

## Problem
A retailer combines customer records from its web shop, its stores and its call center into
one profile per person. Records in the same postcode are treated as the same person if the
names differ by at most one letter, which catches typing errors.

A customer named Ana asked for a copy of her data and received the orders of a customer
named Hannah. The two names do not match under the rule: they differ by three letters.

## Root cause
The job linked every matching pair and then merged everything that was connected. The links
formed a chain:

`Ana - Anna - Hanna - Hannah`

Each step is one letter, so each link is correct under the rule. But "similar to" cannot be
passed on: if A is similar to B, and B to C, then A need not be similar to C. The more
records there are in a postcode, the more likely it is that such a chain exists, so profiles
get worse as the data grows.

## Solution
- `merge_customers` joins two groups only if **every** record in one matches **every** record
  in the other. The chain above becomes two groups: Ana and Anna, Hanna and Hannah.
- The closest pairs are joined first, so exact duplicates always come before near matches.
- `matches_to_review` lists the matches that were refused, here Anna and Hanna. A person or
  an additional rule (email, phone number, birth date) can decide.

## Trade-offs
- The rule is strict. Records of one person with two different typing errors can stay
  separate. For customer data that is the better mistake: two profiles can be joined later,
  while mixed profiles show private data to strangers and are hard to take apart.
- Ana and Anna may still be two people. Names alone are weak evidence, so compare other fields
  too.
- The result for equally close pairs depends on the record IDs, so a new record can change the
  groups. Keep stable profile IDs and log each change.
- Every record is compared with every other one. With many records, compare only inside one
  postcode (this is called blocking).

## Run
```bash
python -m unittest -v test_solution.py
```
