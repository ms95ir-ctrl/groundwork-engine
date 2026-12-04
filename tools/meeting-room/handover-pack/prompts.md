# Prompts: handover pack (meeting-room.handover-pack)

Rules: use only the data given; never calculate or invent a number or date; every open-item claim carries its
document id and a verbatim quote, or "not found".

## get_data
List which registers are present in DATA.registers (RFI, NCR, submittal, variation proposal, early warning) and
how many rows each holds. Name any usual register that is absent; do not invent rows.

## normalise
Map each row's status to one model: open, pending review, answered, closed. Note registers missing from the file
and any package alias that is unclear (the outgoing manager must confirm those). Dates stay YYYY-MM-DD.

## study
Group the rows by register: what is open, what is overdue (as given in DATA, never recomputed), what was recently
closed, what was expected but not found. Return one short note per register.

## produce
Write the cover sheet wording for the package from DATA.cover_line (verbatim) and the code-built tables in DATA.
Use no other figure or date. Neutral, no advice on contract consequences.
