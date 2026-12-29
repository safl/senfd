# Changelog

Each release of senfd has a section here, named by its version, such as
`## 0.3.0`. That section is the text of the release on GitHub.

A release is made by merging a pull request whose last commit is
`ver: bump to vX.Y.Z`. That commit sets `__version__` in
`src/senfd/__init__.py` and adds the `## X.Y.Z` section to this file. When it
lands on `main`, `.github/workflows/release.yml` checks both, takes the build
that the pull request's checks tested, publishes it to PyPI, tags it, and
creates the GitHub release. Release tags are not pushed by hand.

## 0.30.0

A field whose length is the value of another field of the structure has the
new keys `length_by`, the field that gives the length, and `length_scale`, the
number of bytes that each unit of the value stands for. The format of the data
model is 12.

NID of Base 2.4 Figure 342 has the `length_by` NIDL and the `length_scale` 1.
NVMECS of Figure 431 has the `length_scale` 4, since NVMECSS counts dwords, and
BPD of Figure 280 has 131072, since BPSZ counts units of 128 KiB. For an entry
of an array, `length_by` gives the length of each entry, as PHDS of Figure 305.
In the documents of 2026-07-31, 36 fields have the keys.

Both keys are null where the length of the range is a sum or a difference, as
for HMACV of Base 2.4 Figure 689, whose range is one byte longer than HMACS.

## 0.29.0

An entry of an array that one of several structures lays out has the new key
`structure_cases`, and the format of the data model is 11. Each case has the
`structure`, and the field and the value that select it. An Upstream Port
Descriptor of MI 2.2 Figure 182 is laid out by Figure 184 where TYP is 0, and
by Figure 185 where TYP is 1. ENTFMT selects the layout of the entries of Base
2.4 Figure 598. No field is known to select the layout of an entry of the
Discovery log page, Base 2.4 Figure 322, so `selector` is null there. The
entries of MI 2.2 Figure 186 have the `structure` Figure 187.

`sized_by` is also set for a structure that has a `size`, where a field gives
the length of the structure, as LEN of MI 2.2 Figure 187. `size` is the size
of the fields that the figure lays out, and the field can give a larger size.
Ten structures have both keys.

A range of another length than the field that holds its size says is a
candidate erratum: HMACV of Base 2.4 Figure 689, whose range is one byte
longer than HMACS, and KXV of Figure 875, whose range is ten bytes longer than
KXVLEN.

## 0.28.0

A structure whose size varies has the fields that give the size of the whole
structure. The new keys are `sized_by`, `size_unit`, `size_added` and
`size_at_zero`, and the format of the data model is 10.

`sized_by` lists the fields. The size is the sum of their values, in the
`size_unit` "bytes" or "dwords", plus `size_added` bytes. DSZE is the size of
an FDP Configuration Descriptor, Base 2.4 Figure 294, and EHL + EL + 3 is the
size of a Persistent Event, Figure 234. The fields are taken from the
descriptions, or from the range of the last field of the structure.

`size_at_zero` is set where the value 0 is not a size: "unknown" where the
field does not give the size, as TDLPL of the Discovery log page, and
"end_of_list" where the list of these structures ends, as NIDL of a Namespace
Identification Descriptor. A structure with no `size` and an empty `sized_by`
varies in size, and no field is known to give its size.

Twelve more arrays have `counted_by`, among them the entries of the Discovery
log page, counted by NUMREC, and the Extended Attributes, counted by NUMEXAT.

## 0.27.1

A table that defines a field for each value of another field gives the
`cases` of the field. Eight fields had the values of the other field as their
own `values`: PID of CP 1.3 Figures 27 and 42, by PIT; EEID and UEID of Base
2.4 Figure 257, by OTYP; CSS of Figure 366, by CSEL; DLEN of MI 2.2 Figures
109 and 111, by DFORMAT; and CTRLID of Figure 112, by DTYP.

`selector_in` of a case also gives the figure of another command dword that
has the controlling field, as CP 1.3 Figure 40 for PIT of PID in Figure 42.
The format of the data model is still 9.

## 0.27.0

The data model names more values, links fewer figures wrongly, and gives the
count of more arrays. The format of the data model is 9, since an array has
the new key `counted_from_zero` and a candidate erratum has the new kind
`name`.

An array has `counted_by` where the document gives the count in other words
than the acronym of the counting field in the last entry: "represented as M"
for "Host Entry M" in Base 2.4 Figure 400, "the number of Registrant data
structures" in Figure 671, or the field N for "Addressable Namespace n" in
SLM 1.3 Figure 26. `counted_from_zero` is true where the counting field is a
0's based value. A last entry indexed as if such a field held the number of
entries, as "Personality NUMP-1" of Base 2.4 Figure 291, is a candidate
erratum. `maximum` is also set from wordings such as "up to 2,047
identifiers".

A value defined as "Source Range Entries Copy Descriptor Format 4h is used"
has the name "Source Range Entries Copy Descriptor Format 4h", and the rest of
the definition as its description. This names 2h to 4h of DESFMT in SLM 1.3
Figure 11 and 0h to 4h of DESFMT in NVM 1.3 Figure 35.

A log page that no table of log page identifiers lists has the source of the
document that lays it out: 85h, Host Addressable Namespaces, has the source
SLM 1.3 Figure 5 instead of MI 2.2 Figure 144. The log pages 82h to 84h of
CP 1.3, and 0Eh and 28h of NVM 1.3, have the support levels of those
documents in `columns`, where they had the text of Base 2.4 Figure 31 that
refers to those documents.

A feature has the name that the title of its section gives it. A table that
names the feature otherwise is a candidate erratum of the kind `name`, as
"Volatile Write Cached" of Base 2.4 Figure 32 for feature 06h.

A range that ends one bit or byte past its layout is truncated to the layout
and is still a candidate erratum. PID of the Load Program command, "64:00" in
CP 1.3 Figure 42, is bits 63:0 and is no longer left out, and the structure of
NVM 1.3 Figure 134 is 4096 bytes. A range with a bound of "Variable" or "Impl
Spec" is open instead of a formula.

A field is not linked to a figure that its description cites for another
field, as MAXPIDS of Base 2.4 Figure 294 to Figure 656. An entry of an array
that cites a figure is linked only to that figure, as CQED0 and CQED1 of
Figure 435. The layout in Base 2.4 Figure 528, captioned as status values, is
the data structure of feature 78h.

A value has the role that its other columns name, as "Reserved" for SZU 7h to
Fh of Base 2.4 Figure 48. An acronym after a colon is read as the acronym, as
RDMA_QPTYPE of RDMA 1.3 Figure 3, and a version such as "(v1)" stays in the
name.

## 0.26.0

The data model takes up two of the improvements that were known after
0.25.0. CDW0 of the submission queue entry of each Fabrics Command Type has
the fields of Base 2.4 Figure 96, the Command Dword 0 of the Fabrics command,
as its `fields`: CID, PSDT, FUSE and OPC, with a reserved field. The format
of the data model is still 8.

The linting page names the kind, the `code` in the data model, of each
candidate erratum, and lists the kinds `opcode`, `reference` and `caption`,
which it left out.

## 0.25.0

The data model takes up the improvements that were known after 0.24.0. The
format of the data model is 8, since a command set and a candidate erratum
each have a new kind.

The data pointer of each command has the cases of the data pointer of the
Common Command Format, Base 2.4 Figure 93, in the unit of its own figure:
DPTR of Read at bits 127:00 has PRP1 at bits 63:00, PRP2 at bits 127:64
and SGL1 at bits 127:00, selected by PSDT, with the links of the common
ones. A data pointer that its figure says is not used has no cases.

The Fabrics commands of Base 2.4 are the command set "Fabrics", of the new
kind `fabrics`, with one command "Fabrics" of the opcode 7Fh, whose `sqe`
is Command Dword 0 of Figure 96. Each Fabrics command is an operation of
that command, selected by FCTYPE, with its submission queue entry as its
`sqe` and its response as its `cqe`, dwords with the fields in bits, and
the data it transfers in its `structures`.

A command whose section states no fields that it uses has the fields that
its figures lay out as its `uses`, other than reserved fields and fields
that are not used, and `uses_stated` is false for it. The commands of the
Management Interface and the Fabrics command have no such `uses`.

A caption's condition that names a field by its name, as "Select" in Base
2.4 Figure 201, gives `selected_when` with the acronym of the field of that
name in the section of the structure or the nearest section above it, SEL.
The fields of the entries of an array that a row gives by acronym only, as
in Source Range 1 of SLM 1.3 Figure 13, have the name and the acronym that
another entry gives the field at the same range.

A layout headed "Bits" with a field wider than 64 bits that does not start
and end at byte boundaries is read as bytes, and the heading is a candidate
erratum of the new kind `unit`, as Base 2.4 Figures 372 and 373. sate
counts commands, features, log pages and structures as senfd does, each
entity once.

## 0.24.0

The data model now gives a generator of code what xNVMe's generators of
its specification headers and command constructors otherwise derive with
rules of their own. The format of the data model is 7, and a consumer of
0.23.0 has to adapt to the changes below.

Each document has the `name`, the `key` and the `revision` of its
specification, such as "NVM Command Set", `nvm` and `1.3`. A command set
has its `key`, its `title` as the specifications write it, such as "NVM
Command Set" or "I/O Commands", and the key of the `document` whose opcode
table lists it.

A structure has the name its caption gives as `title`, and the parts of the
title as `name`, `owner`, `acronym`, `qualifier`, `optional` and
`condition`: "CC - Controller Configuration" has the name "Controller
Configuration" and the acronym "CC". A structure has a `key` unique among
the structures of its document. The key leaves out "Data Structure", the
name of the document's command set and words such as "I/O Command Set
Specific", and takes them back only where two keys would otherwise be the
same. An operation lists the keys of the structures it transfers, where it
listed their names. A register has its `offset` as a number, with
`offset_base` for a register of a PCI capability and `offset_formula` for
the doorbell registers, and a structure has its `size` in bytes. A
caption's condition, as "when STS field is cleared to 0h" of NVM 1.3
Figure 155, is the structure's `condition`, with `selected_when` where it
compares a field with a value.

Every code in a table of values is typed under the key of its column, and
so are the columns of an opcode table, such as the Function bits "0000
01b". An entry of a table has its `role`, as a field has. A table of status
values has its `status_code_type`, 0 to 3, and its `status_scope`,
`io_command_set` or `fabrics` where the caption confines the codes.

The rows of a group that a column names by index, such as the Source Range
entries of Copy, are one field each, an entry of an array whose `fields`
are the rows at offsets from the start of the entry; `Bits.group` is
removed. The Zone Descriptors and Zone Descriptor Extensions of ZNS 1.5
Figure 37, whose entries alternate, are one array of pairs. The fields of
a case are relative to their field, as PRP2 at bytes 15:08 of DPTR. An
array whose last entry names the field that counts the entries, as "Zone
Identifier NZID-1", has `counted_by`. An entry of an array of no known size
links the one figure it cites, and an entry named as a structure is
captioned, without "Data Structure", links that structure. A field that a
layout of bits lays out, as DW3 of the Completion Queue Entry, has the
fields of that layout as its own, from its own bit 0. A data structure
given in bits whose fields are whole bytes is given in bytes, as the LBA
Format Extension of ZNS 1.5.

A command has the fields its section says it `uses`, and the fields it has
`delegated` to the fields that select their use, as CDW11 to CDW15 of Set
Features to FID. A value of a field selects the structures of the section
its name titles, below a section the field cites, so 00b of PIF selects
the 16b Guard Protection Information formats.

`senfd.layout.words()` gives the integers of 1, 2, 4 or 8 bytes that hold
the bit fields of a layout. `senfd.invariants` gives what of a data model
breaks one of two invariants: the keys of the structures of a document
differ, and the dwords that a document gives a command lie in one section.
The check of the public documents runs it. A command whose opcode table
refers to a section titled for another command is a candidate erratum, as
Migration Receive, Controller Data Queue and Security Receive in Base 2.4
Figure 143.

## 0.23.0

The data model now gives a generator of code what xNVMe's generators of
its specification headers asked for. The format of the data model is 6.

The readers of the PDF and of the `.docx` return a footnote marker as
superscript digits. senfd moves the markers out of names, values and cells
into `footnotes` and `marked`. A raised number after another digit is an
exponent and stays in the text, except after a lone 0 or 1.

A command set has a `kind`, and an I/O command set has its Command Set
Identifier in `identifier`, for example 00h for NVM. Base 2.4 defines some
I/O commands, such as Flush, for use in all I/O command sets. senfd listed
these commands as a command set "I/O", which no document defines, and now
lists them as "Common I/O", of the kind `common_io`. The commands of MI
2.2 Figure 151 are named "PCIe Commands", so that their key differs from
the key of the PCIe transport. A key treats "I/O" as one word, so the key
of Create I/O Completion Queue is `create_io_completion_queue` instead of
`create_i_o_completion_queue`. A consumer of 0.22.0 has to adapt to these
keys.

A log page is one entry for each identifier. The first table of log page
identifiers that lists the identifier gives the name, and the other tables
give `aliases`. The structure of a log page is the figure in the section
that its row cites. Two structures with one name in a document now have
different names, by their kind, by the field that links them, or by their
qualifiers, for example "Timestamp (Set Features)". The PDF reader reads a
figure that the PDF tags inside the table of the figure before as a figure
of its own.

More runs of fields are arrays. A run numbered in hexadecimal is an array,
for example Performance Attribute C1h to FFh Identifier. A run of two or
more fields listed in full is an array, for example TSEN1 to TSEN8. A run
with one entry of another width is an array, and the entry is a candidate
erratum. A list whose ranges a formula or a text such as "NOTE 1" gives is
an array without a count, and so is one entry followed by a last entry
numbered by a name, such as Entry 0 and Entry N of the Discovery log page.
Zone Descriptor and Zone Descriptor Extension of ZNS 1.4, whose entries
alternate, are two arrays. A field of a group of rows that a column names
by index, such as "Source Range 0" to "Source Range 127", has `group`.

`Array.stride` and `Array.lower` are null where the data gives the
offsets, and a consumer of 0.22.0 has to allow for that. An array takes
its `maximum` from the field that counts its entries, for example NUMENT
of the Secondary Controller List. The Exported NVM Subsystem Descriptors
of Base 2.4 Figure 384 are an array with the stride of 260 bytes that the
formula of the last entry gives. Every entry of a run links the structure
that one of its entries links.

A layout of some bytes of another structure, such as NVM 1.3 Figure 126 of
Identify Controller, has `extends`. A field has `encoding` and
`byte_order` where its description, or a paragraph that refers to its
figure, states them. A field also takes them from a field whose value or
bytes it holds, from the NQN fields that state an encoding, and from a
field of the same name, acronym and width in another document.
`encoding_from` and `byte_order_from` name the figure that a taken
encoding or byte order comes from. The two fields of a value split over
two fields, such as NUMDL and NUMDU, have `part`.

STATUS of Base 2.4 Figure 99 is linked to the Status Field of Figure 101.
Base 2.4 draws the Common Completion Queue Entry Layout and the PRP Entry
Layout as diagrams, and senfd reads both as layouts. The first is named
"Completion Queue Entry". The single unnamed row of a register is a field
named after the register. A field is no longer linked to a structure whose
only field it is.

A feature now has `operations`. Dwords in a section titled with a code,
such as the configurations of MI 2.2 Configuration Get, and dwords whose
caption names a field, such as the CNS Specific Identifier dwords of
Identify, are operations of their command or feature. An operation
selected by a Command Set Identifier has the command set in its name, for
example "(Key Value)". The dwords of an operation that lay out the bits of
one field of the dwords of the command name that field in `refines`, for
example LSP of Get Log Page. A condition of dwords of the form "CETYPE is
non-zero" is also given as `selected_when`.

More values have names. A value takes its name from a short definition,
from a column that names it, such as the Management Operation column of
SEL, or from a first sentence of at most three words. In a list where
another value or a range of reserved values has a name, a definition of
one sentence of at most six words is a name, for example "No action" of MO
00h. A lead-in to a list gives no name. senfd moves asides, such as
"(refer to RFC 6234)", from a name to the description, and puts an acronym
in the new `acronym` of the entry, for example CAP of "CAP: Controller
Capabilities". A table of the minimum and maximum values of a field, and a
second table in the cell of a field, give no values of the field.

`value_names()` tidies the text of a column that names a value the same
way, for example "Domain scope" of CPS 10b and "NVMe/TCP" of TRTYPE 3h in
Boot 1.4. A sentence that describes a field gives no name. After a column
that lists codes, only a cell that holds a name and its definition gives a
name, for example "Address" of SGLDST 0h.

senfd lint reports more candidate errata: a numbered field of another
width than the others, a layout one byte larger than a power of two, gaps
in more kinds of layout, one acronym for two fields of a structure, and
acronyms that number a run differently from its names.

## 0.22.0

The data model now links a command to the status values that affect it,
and a case to the figure of its controlling field, and gives a figure in
the section of a feature to the feature. The format of the data model is
5.

A command has `status_codes`, each status value whose "Commands Affected"
names it, by its table, field and value. A name matches a command of the
table's own document first, and otherwise the one command of that name in
another document, as Read of the Zoned Namespace table, a command of NVM.
A case whose controlling field is a field of another figure has
`selector_in`, the figure of that field: the cases of DPTR of the Common
Command Format, by "CDW0.PSDT", link Base 2.4 Figure 92, Command Dword 0.

A figure whose section title ends in feature identifiers goes to those
features, and to no command, even where its caption names a command. Set
Features no longer has Element Action in Command Dword 11, nor Get
Features Generate Default Host Metadata; both go to the Host Metadata
features 7Dh, 7Eh and 7Fh. Controller Data Queue no longer has Command
Dwords 11 to 13 of the feature of that name.

The map of sate-web draws both links: a command leads to the status values
that affect it, an entry of a table of status values lists its commands,
and the controlling field of a case links its figure. Tests drive the map
in a headless browser, which CI installs.

## 0.21.0

The data model now records what a CNS value selects and which tables of
status values belong to a command, and sate-web shows the data model as a
map that a reader moves through by these relations. The format of the data
model is 4.

SGL1 of the Common Command Format, the Fabrics Command SQE, Connect,
Authentication Send and Authentication Receive links to Base 2.4 Figure
116, the Generic SGL Descriptor Format, and PRP1 and PRP2 of DPTR link to
Figure 111. A field that cites a section of several formats links to the
general one that the others refine. A field named by a structure and a
number, as "Zone Descriptor 1", links to that structure. A field that
cites a figure takes the link of the field of the same acronym there. The
same rules link eleven more fields, among them Zone Descriptor 1 of
Extended Report Zones and I/O Completion Queue State 1.

A CNS value has `selects`, the structures that the section its reference
cites lays out. Of the 32 entries of Base 2.4 Figure 336, 20 select a
structure. CNS 00h, 09h and 0Ah cite another document, and select the
structures of the same value there. A value whose CSI column is "Y", and
which selects nothing in its own document, selects the structures of the
same value in each command set, so CNS 05h and 06h select structures of
the NVM, Key Value, Zoned Namespace, Subsystem Local Memory and
Computational Programs Command Sets. An entry of the Command Set
Identifiers, Base 2.4 Figure 337, has `document`, the document it names.
A command has `status_values`, the tables of status values whose name,
without an acronym in parentheses, is the command's name: 62 of the 83
tables, for 53 commands.

sate-web shows a map of the data model at `/map`. The item in focus is at
the centre, what it contains or links to is on its right, and what
contains it or links to it is on its left; a click on a neighbour moves
the focus to it. Each citation in an answer links its item in the map, and
the map asks sate about the item in focus. Each kind of entity has an icon
and a colour of its own, the same on both pages, from the palette of the
theme. `senfd.graph` makes the graph that the map draws, and
`sate-preview-wizard` names the address of the map.

## 0.20.0

The data model now records what a code generator of definitions had to
take from the text of the figures: names of values, byte order, ranges
under conditions, footnotes and the value a description names. The format
of the data model is 3.

A code without a name in its table takes the title of the section its
reference cites, without the "(CNS 01h)" that ends it. A code whose
reference cites another document, as CNS 00h, 09h and 0Ah, takes the
title of the section of that document that names it, and the spec
document keeps the title of every section of each document, in
`sections`. Of the 30 CNS values of Identify that Base 2.4 Figure 336
does not reserve, senfd 0.19.0 named 8; senfd now names all 30, from the
.docx and from the PDF. A reference to the section of another code of the
same table is a candidate erratum, as for CNS 1Fh of Base 2.4, and such a
code takes the section whose title names it. The outline of the Base 2.4
PDF numbers the sections of CNS 14h and CNS 21h both 5.2.14.3.1; senfd
reports that as a document error and keeps both titles.

A status code or other value whose name the PDF wraps over two lines is
read as one name, and in a table of codes given by name alone, a name of
more than four words is the name rather than the description. 18 status
codes of Base 2.4, NVM 1.3, KV 1.4 and Computational Programs 1.3 had no
name before.

A table of numbered records is a structure of an array of them: NVM 1.3
Figure 47, the ranges of Dataset Management, is an array of 256 records
of 16 bytes, each with CATTR, LLB and SLBA. A figure has `mentions`, the
paragraphs of its section before it that refer to it by number, and an
array without a count has `maximum` where they state "up to N" entries of
its name: the Zone Identifiers of the ZNS 1.5 Changed Zone List, 511.

A field that cites no figure links to the one structure as wide as it in
a section it cites, as VER of Identify Controller to the VS property, or
else in its own section or one below it whose name ends in the field's
name, as CATTR of the Dataset Management ranges to Figure 48, "Dataset
Management - Context Attributes". A figure cited only as an example, in
a parenthesis opening "e.g.,", is no link.

The tables a description gives by condition, as "If CDW0.PSDT is cleared
to 00b, then the definition of this field is:", are cases of the field:
DPTR of the Common Command Format has PRP2 and PRP1 for PSDT 00b, and SGL1
for 01b and 10b. A nested table of bits whose fields are named in a
column with another header than "Description" is a layout, as AUS of
Base 2.4 Figure 292 and CDFLAGS of Boot 1.4 Figure 9. A command's own
"Dword 0", as Base 2.4 Figure 382 of Create Exported NVM Subsystem, is a
dword of its completion queue entry. An empty cell beyond the header of a
row no longer drops the row, which lost the SGLS field at bits 01:00 of
Identify Controller from the PDF.

A field of NVMe over TCP Figures 30 and 35 has `placements`: its range
under each condition heading the ranges, HDGSTF=1 and HDGSTF=0, or none
where the figure says the field is not present. A field of a byte diagram
has `byte_order`, "big-endian" or "little-endian", where the figure marks
the bytes of its most and least significant bits; the protection
information formats of the NVM Command Set are big-endian. A field or an
entry has `footnotes`, the numbers of the footnote markers printed after
the last sentence of its description, which the description no longer
ends with.

An entry without a name has `refers_to` where its description names the
value of another field by its acronym and name. The Reporting Options 1h
to 7h of Zone Management Receive, as "List the zones in the ZSE:Empty
state.", refer to the zone states 1h, 2h, 3h, 4h, Eh, Dh and Fh of the
field ZS of the Zone Descriptor, with the acronyms ZSE, ZSIO, ZSEO, ZSC,
ZSF, ZSRO and ZSO.

A feature takes its dwords by the feature identifier in the title of the
section each figure is in. Base 2.4 Figure 503 went to Flexible Data
Placement (1Dh) instead of Flexible Data Placement Events (1Eh), and the
dwords of 82h, 84h, and of 15h and 28h of NVM 1.3, went to no feature.

A name is split from its description at a colon followed by a space, at
a colon after an acronym or its footnote marker, and at a colon without a
space only after a name of two words or more in title case. senfd 0.19.0
named the Reporting Options "List the zones in the ZSE" and so on, and
left KV 1.4 status 87h, "KV Key Does Not Exist:The KV key does not
exist.", without a name.

The PDF reader joins a word broken at its hyphen over two lines, where
it put a space, as in "non- zero" of the caption of NVM 1.3 Figure 156 and
in the descriptions of 66 fields. It reads the table of Base 2.4 Figure
232, which the PDF wraps in a table of one cell, and the extent of a
table now includes the tables nested in its cells, so Figure 348 keeps
byte 00.

The docs dependencies are at their latest releases, Sphinx 9.2.0 and
soupsieve 4.1, and the docs build requires Python 3.13.

## 0.19.0

The data model now records links between figures that a code generator
had to find by reading the descriptions. The format of the data model is
2.

A field whose values are in a table of another figure has `values_in`,
the source of that table. CNS of Identify links to the CNS values in Base
Figure 336, CSI of Identify and of Get Log Page to the Command Set
Identifiers in Base Figure 337, and DTYPE of the Directive commands to the
Directive Types in Base Figure 702. senfd links a table only when the
description of the field refers to its figure, its codes fit in the field,
and the table is named for the field. `senfd.query.tables_of_values()`
returns the linked table, and with `every=True` also the tables of the
same kind in the other documents, for example the CNS values that each
command set specification adds. The entries of the Directive Types now
have names, taken from the first column.

The entries of an array have `array`, with the name without the index,
the index, the first index, the number of entries, the size of an entry
and the offset of the first entry. For example, LBAF0, LBAF1 and LBAF63 of
Identify Namespace are entries 0, 1 and 63 of an array of 64. A field has
`structure`, the source of the structure that lays it out, where its
description refers to the figure of a structure as wide as the field:
LBAF0 links to the LBA Format in NVM Figure 125. An entry of an array can
name the structure instead, as IOCSC0 names the I/O Command Set Vector. A
structure that lays out the entries of an array is a data structure.

A field whose meaning depends on the value of another field of its figure
has `cases`. Each case gives the values of the controlling field that it
applies to, by name and by number, and the name, values and subfields of
the field in that case. ZRAS of Zone Management Receive is the Reporting
Options when ZRA is 0h or 1h, and reserved otherwise; senfd 0.18.0 read
the reporting options as text. senfd also finds the cases of ZRASPF, ZSASO
and ZM in the Zoned Namespace Command Set, of TTSI, EXATLEN and EXATVAL in
the Base specification, and of FEI in the TCP transport.

The 16b, 32b and 64b Guard protection information formats, NVM Figures
155, 156, 157 and 159, are now structures. The figures draw them as
diagrams with one row for each byte, which senfd now reads. The columns
`msb_byte` and `lsb_byte` of a field give the bytes that hold its most and
its least significant bits.

The PDF reader now reads tables nested two levels deep. Before, it copied
the text of the inner table into the outermost cell, which put table text
into the descriptions of 55 fields, and it used the borders of the
enclosing table as columns of the inner table. The data model now has a
field for an unnamed byte whose bits are defined in a nested table, named
after its range, for example "Byte 00".

## 0.18.0

senfd takes the value of an entry of a table of values from the table's
column of codes, whatever its header. Before, a table whose codes are under
a header other than "Value", such as the PDU types of the TCP transport or
the elements of the NBFT, had the name of each row as its value. Across the
eleven documents ratified in 2026, the value of 296 entries changed, and
the name of 221. Words in parentheses after the name of an entry, such as
"(Admin)", stay in the name rather than become its acronym. A field written
"Name (ACRONYM" with the parenthesis left open, as bit 02 of the PCI
Command register is, is read as its name and acronym, and `senfd lint`
reports it as a candidate erratum.

sate answers the questions that give the values for building a command:
"opcode of sanitize", "fid of arbitration", "lpi of error information",
"cns of identify controller" and "dwords of write". After "fid of ",
"lid of ", "lpi of ", "cns of ", "dwords of ", "register " and "offset of ",
Tab offers every name of that kind. The table of question forms opens with
these, gives one example question per row, and says in a line or two what
sate answers with. An identifier asked alone, as "82h", also lists the
status codes and CNS values of it. A value asked in hex without its leading
zero, as "cns 0x5", is found.

sate reads more of the questions written in words. The field asked of is
the name and acronym written last, as "Namespace ID (NSID)". A question
naming an entry of a table of values, by its name, its symbol or with the
table, is read as that entry, as "the PDU type of the ... PDU (ICResp)"
and "At which offset is ... (SQ0TDBL)?". A table of values is named by the
header of its column of codes, as "opcode of NVMe/TCP PDU Types". An answer
counts a term as mentioned where a caption of the document it cites holds
it, as NBFT of the Boot document, or where the answer mentions the acronym
that the term spells out.

In the terminal, the status line is printed above the answer, and the table
of question forms at most 80 columns wide. sate's web page has the senfd
logo in its title button and as its favicon, and Gruvbox with mustard links
is its default theme. The documentation uses the same palette and the new
logo.

The benchmark asks 86 questions, at least three of each of the eleven
documents, each naming the PDF and figure of its answer. It asks Claude
Opus and Haiku through Claude Code from memory, with sate-mcp and with the
PDFs, three sessions each. The CI job of every change has sate answer all
86 from a data model of the public PDFs, and fails unless every answer is
right.

`make refresh` makes the recordings and screenshots that the documentation
shows, and `make benchmark` runs the benchmark of the release that the
checkout is. The records of the benchmark runs are no longer in the
repository: `make benchmark` writes them to `~/git/senfd-results`, and the
documentation publishes the report of each run.

## 0.17.0

sate says what a status of a completion means. Ask "what does status
0x4281 mean?" with the status as nvme-cli and Linux print it, "dw3
0x80050007" with Dword 3 of the completion, or "what does SCT 1 SC 80h
mean for Write?" with its type and code. The status is split by the bits
the data model holds of the figure of the Status Field, and its code is
looked up in the tables of status codes of its type, each cited. `sate
status 4281h` and the MCP tool `status` do the same. "status 82h" is now
read as a status, SCT 0h and SC 82h; "status code 82h" and "SC 82h" still
ask of a code of any type.

The menu of common questions shows each as an example with names from the
data model, as "which bit of cdw12 of Write is FUA?", rather than with
placeholders, the names marked as what to swap for your own.

The front page of the documentation has a third tab, Interactive (Web UI),
which shows sate's web page answering a question, beside the recordings of
sate in a terminal, now named Interactive (TUI) and Scripted (CLI). The
command that starts the wizard follows the tabs.
`toolbox/web_screenshots.py` takes the screenshots again when the page
changes, with playwright, now in the extra `dev`.

`sate-preview-wizard` looks for a free port from 8899 rather than 8000,
which many development servers use.

## 0.16.0

The new command `sate-preview-wizard` gives sate's web page on your own
machine, with nothing hosted: `pipx run --spec senfd sate-preview-wizard`,
or `uvx --from senfd sate-preview-wizard`. Where there is no data model,
the wizard lists the specifications it will download from nvmexpress.org,
and asks before it makes the data model, because only members of NVM
Express may make and use it. It checks each PDF against its SHA-256, makes
the data model in `~/.cache/senfd`, starts `sate-web` and opens the page in
the browser. The next run opens the page straight away.

The data model records its format, the shape its schemas give, which senfd
bumps whenever the shape changes. The merged data model also records three
SHA-256 hashes: of the documents it is made from, of the source of the
senfd that read them, and of the two together. Two data models with the
same combined hash are the same, and where answers differ, the other two
say whether the documents or the reading differ. The wizard makes the data
model again when its format or its documents are not the current ones.

`python -m senfd.cli` now exits with the status senfd reports, rather than
always 0.

## 0.15.0

The new command `sate-web` serves sate's answers on a web page. The page
completes a question as it is typed, and Enter or a click on a menu entry
submits it. The keys are listed under the input field. Answers cite their
figures as links to the PDF pages on nvmexpress.org. When a question names
nothing in the data model, the page suggests up to five names close to it.
The count of documents above the field opens a table of the documents in
the data model, with links to the PDFs. The page has five colour themes,
One, Solarized, Gruvbox, Catppuccin and Rosé Pine, each with a light and a
dark mode, and every theme meets the WCAG contrast ratios for text, links
and borders. `sate-web` has no login. When `sate-web` is reachable over a
network, put it behind a proxy that admits only NVM Express members.

When `SATE_MCP_TOKEN` is set, `sate-web` also serves the tools of
`sate-mcp` at `/mcp`, over MCP's streamable HTTP transport, to clients that
send the token as a bearer token.

Making the data model of the 11 published PDFs now peaks at 423 MB of
memory instead of 4.76 GB. The PDF reader keeps only the 16 most recently
read pages, and of each character only the keys that senfd uses.

The completion menu in `sate` and `sate-web` now lists a name that is typed
in full, first among the names that begin with it.

## 0.14.0

senfd now requires Python 3.13 or later, and is tested on 3.13, 3.14 and
3.15. The container image is built on Python 3.15.

Two kinds of field name are read as the figures mean them. A name that only
begins with "Reserved", "Obsolete", "Vendor Specific" or "Ignored" is now a
field's name, so fields such as Vendor Specific Information Available no
longer get the role `vendor_specific`. A name followed by its acronym and an
aside in parentheses, without a colon, now keeps its acronym, so the last
entry of NVM 1.3, Figure 41, matches the entries before it.

Continuous integration now runs `sate --llm` in the container image against
a llama-server with a small language model, with and without
`--llm-model`.
A release pull request now fails its checks when it lacks commits of
`main`, since it could not be released once merged.

The benchmark was run again with Qwen 2.5 7B and 1.5B as the local language
models, and the documentation's recordings were made again. The
documentation says that sate answers instantly, and its copyright runs to
the year it is built.

## 0.13.0

A data model made by an earlier senfd no longer loads and must be made
again: a field now says what it is, by `role` and `kind`.

A figure's range is made by its type or reported. It is a span of numbers,
a formula of values the figure names, written plainly as `upper:lower`, or
left open; text that is none of these is a candidate erratum, as are
bounds whose upper is below the lower whatever the values they name. A
field is made with a name, or as what holds a place, reserved, obsolete,
vendor specific or ignored; a row giving neither is listed by `senfd lint`
as a row that names no field. A figure laying out a whole data structure,
log page or register is held to covering it, unless it leaves rows out
or gives a formula between. The eleven public PDFs go from 3 candidate
errata to 11.

The kinds of ranges, roles, captions, typed values and errata are in the
JSON schema, so a data model can be verified for its format by any JSON
Schema validator, with no part of senfd.

`sate --llm-model NAME` asks a server holding several language models for
that one. With verbose, a field's description is given whole. A value of a
typed column can be not applicable, with its footnotes. The PDF reader
joins the pages of a figure in the order of the pages, and no longer takes
the borders of a cell for those of a table nested in it.

The documentation says what `sate --llm` and `sate-mcp` are each for.

## 0.12.0

`senfd-query` is gone. What reading the documents found is senfd's to
list, as `senfd lint` and `senfd errata`; a lookup is the expert's, as
`sate command write 12`, `sate feature 07h` or `sate structure controller
status`, its name taking several words without quotes. A question in
quotes is still read as a question, whatever its first word.

A PDF published with its tracked changes shown is a document error,
listed once a document with how much is struck through and where it
starts: the published Base 2.4, Boot 1.4 and Management Interface 2.2
carry them. Only a filled rectangle strikes text through, as Word prints
one, so the labels of arrows and dimension lines in diagrams are no
longer dropped as deletions.

Bits nested in a range of bytes are held to the bits of those bytes, so
bits 15:3 under the one byte 362 of Base 2.4's Identify Controller are a
candidate erratum. The README's notices are four short ones, and sate is
introduced as an expert on the subject a data model describes.

## 0.11.0

A data structure laid out in both bytes and bits, a heading row naming each
byte range with the rows of its bits below it, is read as such: each byte
range is a field named by its heading, and its bits are a layout nested in
it. Before, the byte ranges were lost and the headings became fields of
their own. The files senfd writes are indented JSON, so that a diff of two
data models shows what changed.

The README says what senfd and sate are and what the data model is for,
with the cautions in a box, and points to the documentation for the rest.
The documentation shows the expert's session and its command line in tabs,
and tells where the names come from on a page of their own.

The benchmark's configuration runs on any machine, with the public PDFs,
llama-server from PATH and language models downloaded from Hugging Face,
rather than being that of one lab machine. senfd is type-checked against
its dependencies, pydantic among them, and ruff catches a name rebound over
an argument or its own loop variable.

## 0.10.0

`pipx install senfd` installs all of senfd: the PDF reader, and the
expert's prompt, rendering and MCP server, which were the extras `pdf` and
`sate`. The extras remain, empty, so `senfd[sate,pdf]` still installs.
Where installing these is the problem, a container image of senfd is
published with each release, as `ghcr.io/safl/senfd`; it holds no
specification, and the documents and the data model are mounted into it.

An answer about a field, made from the published PDFs, ended "is bits
29:26 of" and stopped; it says again where the field is, "of cdw12 of
Write", and the figure to read it in. `senfd --help` says what a skip list
is, without a heading of its own.

The README and the documentation open with what senfd and sate are: a
diagram of senfd making the data model, and a recording of sate answering
from it. The documentation has a page for each step of using them, in the
order they are taken, with no walk-through repeating them; the expert's
page leads with its links to the pages of the specifications, and tells
the session apart from the command line. The contributing guide says what
a change must carry, and that no specification goes into the repository.

## 0.9.2

The package is as in 0.9.1; this release brings its description on PyPI,
the README, up to date. The benchmark's report and tables give the
frontier language models the time they took beside their cost, the time
of the one call that answers every question and its share for each, and
the transcripts of the run of 2026-11-09, which the pages send a reader
to for every answer, are back in `benchmark/results/2026-11-09/bench`.

## 0.9.1

`sate` answers from the tables of values: `status code 82h`, `status code
type 1h`, `CNS 05h`, or `status code of zone boundary error`, each entry
with its table and the figure it is in; `senfd-query value` and the `value`
tool of `sate-mcp` do the same. A name asked as a log page's identifier,
"the log page identifier of Cross-Controller Reset", is the log page's, not
the command's of that name; a structure is named by what its command
qualifies, "Identify Namespace" of "Identify - Identify Namespace", and
where several documents define a structure of one name, the Base
specification's comes first. The opcode asked alone, "opcode of sanitize",
is answered with the opcode alone, and `describe` before a field asked by
its acronym adds its description. Completion offers only names of the
kind the question asks for.

The benchmark asks 71 questions, where it asked 30: the bits of the CAP,
CC, CSTS and CRTO registers, the byte offsets of fields of the Identify
data structures, the opcodes of the Key Value, Zoned Namespace, Subsystem
Local Memory, Computational Programs and NVMe-MI commands, the identifiers
of the features and log pages added in 2026, status codes and CNS values,
each checked against its figure. Its grader reads a closed-book answer by
the values it writes, so "1Fh (Namespace Admin Label)" is right and "82h
or 83h" is wrong, and a text answer by the line about the field asked, a
row marked in bold or not.

The documentation opens with a Get started page, from nothing to a data
model and an expert to ask, and the pages and the README are cut to what
they must say. Two recordings are new: the eleven published PDFs read into
one data model and linted, and a session that walks from completion to a
question the data model cannot answer. `senfd` says where it wrote from
the home directory, and counts the worked examples apart from the figures
it does not model.

## 0.9.0

senfd is a package of two tools: `senfd` makes the data model, and `sate`,
Senfd Ask The Expert, answers from it. `senfd-ask` is now `sate`, and
`senfd-mcp` is `sate-mcp`, both of the extra `sate`, which replaces the
extras `ask` and `mcp`; the package `senfd.ask` is `senfd.sate`.

senfd reads the specifications from the PDFs NVM Express publishes for
anyone, as well as from the .docx its members hold, and gives the same
data model of either: with the extra `pdf`, `senfd specification.pdf`. A
PDF must keep the structure of its tables, as NVM Express's do; one
without is refused. A CI job makes the data model of each of the eleven
published PDFs and compares it with what is expected, downloading them
into a cache and uploading nothing; it merges them into one data model,
and has `sate` answer the benchmark's questions from it, every one right.
The README and the documentation say that senfd is experimental, not
endorsed by NVM Express, that the data model is derived from the
specifications and under their terms, and how to make it.

Read from the PDFs, a figure going on past a page break keeps one copy of
its header and a row broken across the page whole; a table's columns are
found where its rules meet its borders, so a border far from centred text
is no longer lost, which brings twelve more figures of the Base
specification and the features of the Management Interface into the data
model; the deletions a specification published with its tracked changes
shows struck through are left out, as they are of a `.docx`; and text Word
tags into a cell but prints below the table is left out of the cell. Read
from the `.docx`, a paragraph of a list is led by the label Word shows,
"1.", "a)" or a bullet, so the notes of a figure keep their numbers and
read as the PDF does.

Each fact cites its document, section, figure and page, and where the
document is one NVM Express publishes as PDF, the citation of `senfd-query
--markdown`, `sate` and `sate-mcp` links to that page of the PDF: the data
model carries the SHA-256 of the file each document was made from, and the
page of the PDF each figure is on, as "page 213, PDF page 238". `sate` opens
each answer with a rule naming the question and pages an answer taller than
the terminal from its top; `describe` or `explain` before a question answers
it with the descriptions of the fields; and the bits of a byte in a data
structure stand in a column of their own beside the bytes. The PDF reader
reads a header turned by 90 degrees the way it runs, places a figure in its
section by the outline's destinations, carries a table nested in a cell past
a page break, and makes one again a range wrapped by a narrow column; and a
field named with a range in brackets, as `KV Key[63:00]`, keeps its name
whole. senfd needs Python 3.11 or later.

`senfd-query lint` lists what an author acts on first: the candidate errata,
and the document errors, which were only in each document's error log and
are now in the data model, each by its document and the figure it follows.
Every line of the lint cites as the errata do, names read as words, and a
range of identifiers giving the "h" once, or a column of sentences, is read
as what it is rather than as an erratum. A run of `senfd` names the command
listing what it found for the data model it wrote, and a missing document is
an error.

Every type and field of the data model is described in its schema.

`senfd-query command` finds a command by its opcode, as "8Ch", and errata
in an annex no longer stop `senfd-query errata`. `sate-mcp`
says what it is with `--help`, and its tools' descriptions are without the
indentation of their docstrings.

## 0.8.0

`senfd-query lint`, and the MCP tool `lint`, list what reading the figures as
data found, for the authors apart from for senfd: candidate errata, figures of
no shape senfd models with worked examples apart, and dwords no command,
feature or operation claims. An erratum found in many rows of a figure is said
once, with the number of rows, and columns and kinds read as words. A run of
`senfd` ends by saying what it made and what to look at, the document errors
say what they found, and the error logs are named as the other outputs.

`senfd-ask` answers which feature or log page holds a field, as "Which log page
reports sanitize progress?", and a feature or log page by identifier whatever
command carries it, as "feature 02h of Set Features".

The documentation describes the parts of the data model and how stable its
schema is, and says that the xNVMe generator is proposed to xNVMe.
`senfd-query` without a data model says how to make one, and the package says
it needs Python 3.10 or later.

## 0.7.0

The data model says what each value is rather than its text, and holds the
structure behind the fields. The values of requirement, yes/no and
identifier columns are typed, as a level, a flag, an identifier or a range,
with their footnotes, or as a note, a reference, reserved or vendor specific,
and a value of no form its column holds is an erratum. Fields sharing bits
are the alternatives of a union. A field has the values it takes, and a field
selecting operations, as the select field of Migration Send, gives each
operation its dwords. A table of values has the scope its caption confines it
to, so the status codes of I/O commands and of Fabrics commands are told
apart. A register whose layout is a format it shares with others, as the
version register, is named by the section describing it.

`senfd-query --markdown` gives the fields of a command, feature, log page or
structure as a Markdown table, for an answer shown to a person, and a command
found by a search says its opcode.

`senfd-ask` answers a question as an expert would, at once: names, acronyms
and the words of questions complete as they are typed, from where a name
starts in the question and with its kind shown, each answer is a table
citing its figure, and an answer not mentioning every term of the question
that names something is withheld as not known. With `--llm URL`, a language
model served by llama.cpp reads the question and chooses the lookup,
constrained by a schema to a query and its argument, and writes nothing of
the answer. It is the extra `ask`.

The session of `senfd-ask` is made for someone who does not yet know how to
ask: it opens with the questions it answers in a menu, completes each part
of one by what comes next, the fields of the very dword asked of after
"is", colours what it recognises, says at the bottom how the question is
read so far above the keys that do something at that moment, ends an
answer asked of a field by saying where the field is, and keeps the
questions asked for the next session. `senfd.ask` is a package of one
module a step a question passes through.

The documentation says what the data model is for, with recordings of
`senfd-ask` and a benchmark against frontier language models. The
benchmark is kept in `benchmark/`, a cijoe workflow with the record of its
run, for anyone holding the documents to repeat. The sources follow the
REUSE specification, checked by pre-commit, and the tests fail below 95%
coverage.

Writing headers from the data model is left to the project consuming it, as
xNVMe does with a generator run by yace; senfd makes the data model.

## 0.6.0

The model holds only values that are what their kind must be. An acronym that
is not one is left out, and a field whose bounds are reversed or lie beyond the
dwords it is of is left out whole; those, the bits of a command's dwords that
no figure gives a field, and an opcode that is not a value, are errata, each
saying the document, section, figure and page it is in. `senfd-query errata`
and the MCP tool `errata` list them, for the documents to be corrected.

## 0.5.0

senfd makes a model of the specification to generate code from and to
answer questions with. Each figure is normalised by the shape of its table,
decided by its header with columns matched by name, and by the subject its
caption names, and every normalisation is a diagnostic, which makes senfd a
linter of the documents too. From that, the specification document holds the
command sets with each command's dwords and directive operations, the features
and log pages by identifier, the structures and the tables of values, each
citing its document, section, figure and page. `senfd-query` answers from the
merged model, and `senfd-mcp`, with `senfd[mcp]`, serves the same answers to an
agent over MCP, by command, feature, log page, structure, field and section.

The enriched figure document, its 49 caption categories, the model document and
merged.model.document.json are gone; merged.spec.document.json takes the place
of the last. The skip lists apply to the normalised stage.

The plain stage reads the text of Word's fields, the number of a figure among
them, and finds the tables of figures that it missed, among them a caption
after an empty cell, a table wrapped in another, and two figures in one table.

## 0.4.0

The example document is written by `toolbox/example_docx.py` and holds a
figure of every category, and a test fails when a category has none. The
general command status category is dropped, as no figure could land in it.

The model gives a command its dword pairs, its data and metadata pointers,
and the condition a dword is described for, and the dwords that another
document describes. The merged model combines a command set listed by more
than one document, and no longer merges in a merged model left in the output
folder by an earlier run.

## 0.3.0

Figures are enriched by their table's grid as well as by their caption: a
category whose grid does not match the table is passed over, columns the grid
does not name are allowed, and rows of uneven length are an error. A figure
matching several categories is left uncategorized, with an error naming them,
and the categories are written so that no figure of the Base, NVM, ZNS and KV
specifications matches two; the data structures are split into log pages,
PRP entries, create queue and management operation specific fields, and
command data.

New categories cover status values and status codes, formats, data types,
descriptors, parameter fields, completion and submission queue entries,
asynchronous event information, requirements, log specific identifiers, the
RPMB flow, dword 0, state transition conditions, responses, attribute
entries, additional hardware error information, message fields, NVMe
management and PCIe request dwords, PDUs and mapping tables.

`--skip-figures` takes a TOML list of figure captions to leave out, with a
description of why; `skiplists/` has such lists for the Base, Boot,
Management Interface, NVM and Computational Programs specifications. The enriched figure document records
the figures skipped, and counts those categorized, uncategorized, nontabular
and skipped, with the highest figure number. A skip element matching other
than the number of figures it states names both counts.

A model document, and one merged from several documents, is written from the
enriched figure documents. The output files of each document are named by it
in the `--output` directory rather than put in a folder of their own.

The documents are written and read as UTF-8 on every platform; on Windows
they were written in the platform's encoding, which a JSON reader elsewhere
does not read.

A release is made by merging a version bump, as described above, rather than
by pushing a tag. The package version is read from `senfd.__version__`.
