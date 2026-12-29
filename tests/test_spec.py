# SPDX-FileCopyrightText: Simon A. F. Lund <os@safl.dk>
#
# SPDX-License-Identifier: LGPL-2.1-only

import json
import runpy
from argparse import Namespace
from pathlib import Path

import pytest

import senfd.pipeline
from senfd.documents.spec import Source, SpecDocument, Structure, merge

OPCODES = ("Function", "Data Transfer", "Combined Opcode", "Command", "Reference")


def spec_of(path, tmp_path):
    """The specification document senfd makes of the document at 'path'"""

    tmp_path.mkdir(parents=True, exist_ok=True)
    senfd.pipeline.process(path, tmp_path, Namespace(skip_figures=None))
    (spec,) = tmp_path.glob(f"{path.stem}.spec.document.json")
    return SpecDocument.model_validate_json(spec.read_text(encoding="utf-8"))


def other_document(tmp_path, rows):
    """A document of an opcode table of the "Bar" command set of 'rows'"""

    toolbox = runpy.run_path("toolbox/example_docx.py")
    path = tmp_path / "docx" / "other.docx"
    path.parent.mkdir(exist_ok=True)
    caption = "Opcodes for Bar Command Set Commands"
    toolbox["write"](path, [(caption, {"header": OPCODES, "rows": rows})])
    return path


def test_a_command_has_its_dwords_pointers_and_conditions(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    ding = spec.command_sets["foobar"].commands["ding"]

    assert ding.opcode == 0x01
    assert sorted((d.lower, d.upper, d.condition) for d in ding.sqe) == [
        (2, 3, None),
        (4, 5, None),
        (6, 9, None),
        (10, 10, None),
        (11, 11, "Foo Mode is set"),
        (14, 15, None),
    ]
    (cdw10,) = [d for d in ding.sqe if d.lower == 10]
    assert [(f.acronym, f.upper, f.lower) for f in cdw10.fields] == [
        (None, 31, 16),
        ("FCNT", 15, 0),
    ]
    assert cdw10.source.figure_nr == 2
    assert [(d.lower, d.fields[0].acronym) for d in ding.cqe] == [(0, "FRES")]


def test_a_command_name_is_without_its_footnote_marker(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)

    ring = spec.command_sets["foobar"].commands["ring"]
    assert ring.name == "Ring"
    assert 10 in [d.lower for d in ring.sqe]


def test_the_io_commands_of_every_io_command_set_are_named_common_io():
    """
    Base 2.4 Figure 645, "Opcodes for I/O Commands", lists the I/O commands of every I/O
    command set, for example Flush. These commands are not a command set "I/O".
    """

    from senfd.documents.spec import command_set_name

    assert command_set_name("I/O") == "Common I/O"
    assert command_set_name("NVM Command Set I/O") == "NVM"
    assert command_set_name("Admin") == "Admin"


def test_a_command_set_has_its_key_its_title_and_the_key_of_its_document():
    """
    "Opcodes for NVM Commands" of NVM 1.3 Figure 22 names the NVM Command Set, "Opcodes
    for I/O Commands" of Base 2.4 Figure 645 the I/O Commands, and "Opcodes for PCIe
    Commands using an Out-of-Band Mechanism" of MI 2.2 Figure 151 the PCIe Commands
    """

    from senfd.documents.spec import command_set_title

    assert command_set_title("NVM") == "NVM Command Set"
    assert command_set_title("Zoned Namespace Command Set I/O") == (
        "Zoned Namespace Command Set"
    )
    assert command_set_title("I/O") == "I/O Commands"
    assert command_set_title("PCIe Commands using an Out-of-Band Mechanism") == (
        "PCIe Commands"
    )


def test_the_command_set_of_an_opcode_table_has_its_key_title_and_document():
    spec = document_of(
        figure_of(
            22,
            "Opcodes for Foo Commands",
            ("Combined Opcode", "Command"),
            ("01h", "Foo Write"),
        ),
        stem="NVM Express Foo Command Set Specification, Revision 1-0 Ratified",
    )

    (foo,) = spec.command_sets.values()
    assert (foo.key, foo.title, foo.document) == ("foo", "Foo Command Set", "foo")


def test_the_bits_of_an_opcode_and_whether_the_nsid_is_used_are_typed():
    """Base 2.4 Figure 143 gives the Function bits of an opcode as "0000 01b", and
    "Namespace Identifier Used" as Yes, No or a note"""

    spec = document_of(
        figure_of(
            143,
            "Opcodes for Admin Commands",
            (
                "07:02",
                "01:00",
                "Combined Opcode",
                "Namespace Identifier Used",
                "Command",
            ),
            ("0000 01b", "10b", "06h", "Yes", "Foo Identify"),
            ("0000 10b", "00b", "08h", "NOTE 6", "Foo Abort"),
        ),
    )
    (admin,) = spec.command_sets.values()
    typed = {
        name: {k: (t.kind, t.lower, t.flag, t.note) for k, t in command.typed.items()}
        for name, command in admin.commands.items()
    }
    assert typed == {
        "foo_identify": {
            "07_02": ("number", 1, None, None),
            "01_00": ("number", 2, None, None),
            "namespace_identifier_used": ("flag", None, True, None),
        },
        "foo_abort": {
            "07_02": ("number", 2, None, None),
            "01_00": ("number", 0, None, None),
            "namespace_identifier_used": ("note", None, None, 6),
        },
    }


def test_a_reference_to_a_section_without_the_command_s_dwords_is_an_erratum():
    """Base 2.4 Figure 143 gives section 5.2.17, Manage Exported Namespace command, for
    Migration Receive, whose dwords are in section 5.2.20, and 5.2.13 for Get Log Page,
    whose dwords are in 5.2.13"""

    from senfd.documents.spec import Command, CommandSet, Dwords, check_references

    def command(name, reference, section):
        dwords = Dwords(
            lower=10,
            upper=10,
            source=Source(document="Base", figure_nr=2, section=section),
        )
        return Command(
            name=name,
            opcode=2,
            sqe=[dwords],
            columns={"reference": reference},
            source=Source(document="Base", figure_nr=143),
        )

    document = SpecDocument()
    document.command_sets = {
        "admin": CommandSet(
            name="Admin",
            commands={
                "foo_receive": command("Foo Receive", "5.2.17", "5.2.20"),
                "foo_log": command("Foo Log", "5.2.13", "5.2.13.1"),
                # A section the document does not have says nothing
                "foo_send": command("Foo Send", "9.9", "5.2.21"),
            },
        )
    }
    document.sections = {
        "Base": {
            "5.2.13": "Foo Log command",
            "5.2.17": "Bar Namespace command",
            "5.2.20": "Foo Receive command",
        }
    }
    check_references(document)
    check_references(document)
    assert [(e.code, e.found, e.message) for e in document.errata] == [
        (
            "reference",
            "5.2.17",
            "Foo Receive: the Reference column gives section 5.2.17, and the dwords "
            "of the command are in section 5.2.20",
        )
    ]


def test_a_dword_has_the_fields_of_the_layout_of_bits_it_links_from_its_own_bit_0():
    """
    DW3 of the Completion Queue Entry of Base 2.4 Figure 97 is laid out by Figure 99,
    whose STATUS at bits 31:17 is laid out by Figure 101 at bits 31:17
    """

    figures = [
        figure_of(
            97,
            "Foo Queue Entry",
            ("Bytes", "Description"),
            ("03:00", "Dword 0 (DW0): Defined in Figure 99."),
        ),
        figure_of(
            99,
            "Foo Queue Entry: DW 0",
            ("Bits", "Description"),
            ("31:17", "Status (STATUS): The status. Refer to section 4.2.3."),
            ("16", "Phase Tag (P): The phase."),
            ("15:00", "Command Identifier (CID): The command."),
        ),
        figure_of(
            101,
            "Foo Queue Entry: Status Field",
            ("Bits", "Description"),
            ("31", "Do Not Retry (DNR): Do not."),
            ("30:17", "Status Code (SC): The code."),
        ),
    ]
    for figure, section in zip(figures, ("4.2.1", "4.2.1", "4.2.3")):
        figure.section = section
    spec = document_of(*figures)
    entry = next(s for s in spec.structures if s.source.figure_nr == 97)
    (dw0,) = entry.fields
    assert dw0.structure is not None and dw0.structure.figure_nr == 99
    assert [(f.acronym, f.range) for f in dw0.fields] == [
        ("STATUS", "31:17"),
        ("P", "16"),
        ("CID", "15:00"),
    ]
    status = dw0.fields[0]
    assert [(f.acronym, f.upper, f.lower, f.range) for f in status.fields] == [
        ("DNR", 14, 14, "14"),
        ("SC", 13, 0, "13:00"),
    ]
    figure = next(s for s in spec.structures if s.source.figure_nr == 101)
    assert [(f.upper, f.lower) for f in figure.fields] == [(31, 31), (30, 17)]
    merged = merge([spec])
    entry = next(s for s in merged.structures if s.source.figure_nr == 97)
    assert [f.acronym for f in entry.fields[0].fields[0].fields] == ["DNR", "SC"]


def test_a_data_structure_in_bits_of_whole_bytes_is_given_in_bytes():
    """ZSZE and ZDES of the LBA Format Extension of ZNS 1.5 are at bits 63:00 and 71:64;
    MXPS of the Power State Descriptor is at bit 24, within a byte"""

    spec = document_of(
        figure_of(
            50,
            "Foo Extension Data Structure",
            ("Bits", "Description"),
            ("127:72", "Reserved"),
            ("71:64", "Foo Size (FSZ): The size."),
            ("63:00", "Foo Zone (FZ): The zone."),
        ),
        figure_of(
            340,
            "Foo Power Data Structure",
            ("Bits", "Description"),
            ("31:25", "Reserved"),
            ("24", "Foo Scale (FS): The scale."),
            ("23:00", "Foo Power (FP): The power."),
        ),
    )
    extension, power = spec.structures
    assert extension.unit == "bytes"
    assert [(f.range, f.upper, f.lower, f.width, f.unit) for f in extension.fields] == [
        ("15:09", 15, 9, 7, "bytes"),
        ("08", 8, 8, 1, "bytes"),
        ("07:00", 7, 0, 8, "bytes"),
    ]
    assert extension.size == 16
    assert power.unit == "bits"


def test_a_caption_s_condition_is_the_condition_of_the_structure():
    """NVM 1.3 Figures 155 and 156 are the 16b Guard Protection Information Format "when
    STS field is cleared to 0h" and "when STS field is non-zero" """

    spec = document_of(
        figure_of(
            155,
            "16b Foo Format when STS field is cleared to 0h",
            ("Bytes", "Description"),
            ("01:00", "Foo Guard (FG): The guard."),
        ),
        figure_of(
            156,
            "16b Foo Format when STS field is non-zero",
            ("Bytes", "Description"),
            ("03:00", "Foo Guard (FG): The guard."),
        ),
    )
    cleared, nonzero = spec.structures
    assert (cleared.name, cleared.condition) == (
        "16b Foo Format",
        "STS field is cleared to 0h",
    )
    assert cleared.selected_when is not None and nonzero.selected_when is not None
    assert cleared.selected_when.model_dump() == {
        "field": "STS",
        "comparison": "==",
        "value": 0,
    }
    assert nonzero.selected_when.comparison == "!="
    assert (cleared.key, nonzero.key) == (
        "16b_foo_format_sts_field_is_cleared_to_0h",
        "16b_foo_format_sts_field_is_non_zero",
    )


def test_a_value_named_as_a_section_the_field_cites_selects_its_structures():
    """PIF of NVM 1.3 Figure 128 cites section 5.3.1, and its value 00b is "16b Guard
    Protection Information", the title of section 5.3.1.1, which holds Figure 155"""

    from senfd.documents.spec import link_subsections
    from senfd.tables import Cell

    figures = [
        figure_of(
            128,
            "Foo LBA Format",
            ("Bits", "Description"),
            (
                "8:7",
                Cell(
                    text="Foo Information Format (FIF): The format (refer to section "
                    "5.3.1).",
                    tables=[
                        table_of(
                            ("Value", "Definition"),
                            ("00b", "16b Foo Information"),
                            ("01b", "32b Foo Information"),
                        )
                    ],
                ),
            ),
            ("6:0", "Reserved"),
        ),
        figure_of(
            155,
            "16b Foo Information Format",
            ("Bytes", "Description"),
            ("01:00", "Foo Guard (FG): The guard."),
        ),
        figure_of(
            156,
            "16b Foo Information Write Example",
            ("Bytes", "Description"),
            ("01:00", "Foo Guard (FG): The guard."),
        ),
    ]
    for figure, section in zip(figures, ("4.1", "5.3.1.1", "5.3.1.1")):
        figure.section = section
    spec = document_of(*figures)
    spec.sections = {
        "example": {"5.3.1.1": "16b Foo Information", "5.3.1.2": "32b Foo Information"}
    }
    link_subsections(spec)
    (fif,) = [f for f in spec.structures[0].fields if f.acronym == "FIF"]
    assert [[s.figure_nr for s in v.selects] for v in fif.values] == [[155], []]


def test_a_command_has_the_fields_its_section_says_it_uses_and_delegates():
    """
    Base 2.4 says "The Migration Send command uses the Command Dword 10 field and Command
    Dword 14 field. The use of the Data Pointer field, Command Dword 11 field, ... and
    Command Dword 15 field is specific to the management operation specified by the
    Select field." Set Features delegates CDW11 to CDW15 as "Feature specific". Base
    2.4 names Fabric Zoning Lookup "FZL" in its sentence, and Directive Receive writes
    "Command Dword 12 and Dword 13".
    """

    from senfd.documents.spec import Delegation

    opcodes = figure_of(
        1,
        "Opcodes for Admin Commands",
        ("Combined Opcode", "Command"),
        ("41h", "Foo Send"),
        ("09h", "Foo Features"),
        ("7Ch", "Foo Directive Send"),
    )
    send = figure_of(
        2,
        "Foo Send - Command Dword 10",
        ("Bits", "Description"),
        ("31:08", "Reserved"),
        ("07:00", "Select (SEL): The operation."),
    )
    send.mentions = [
        "The Foo Send command uses the Command Dword 10 field and Command Dword 14 "
        "field. The use of the Data Pointer field, Command Dword 11 field, Command "
        "Dword 12 field, Command Dword 13 field, and Command Dword 15 field is specific "
        "to the management operation specified by the Select field . All other command "
        "specific fields are reserved."
    ]
    features = figure_of(
        3,
        "Foo Features - Command Dword 10",
        ("Bits", "Description"),
        ("31:08", "Reserved"),
        ("07:00", "Feature Identifier (FID): The feature."),
    )
    features.mentions = [
        "The Foo Features command uses the Data Pointer and Command Dword 10. The use "
        "of Command Dword 11, Command Dword 12, Command Dword 13, Command Dword 14, and "
        "Command Dword 15 fields are Feature specific. If Command Dword 11 is not used, "
        "then it is reserved."
    ]
    directive = figure_of(
        4,
        "Foo Directive Send - Command Dword 11",
        ("Bits", "Description"),
        ("31:16", "Directive Specific (DSPEC): The value."),
        ("15:08", "Directive Type (DTYPE): The type."),
        ("07:00", "Directive Operation (DOPER): The operation."),
    )
    directive.mentions = [
        "The FDS command uses the Data Pointer, Command Dword 10, and Command Dword 11 "
        "fields. Command Dword 12 and Dword 13 may be used based on the Directive Type "
        "field and the Directive Operation field."
    ]
    spec = document_of(opcodes, send, features, directive)
    commands = spec.command_sets["admin"].commands
    assert commands["foo_send"].uses == ["CDW10", "CDW14"]
    assert commands["foo_send"].delegated == [
        Delegation(
            fields=["DPTR", "CDW11", "CDW12", "CDW13", "CDW15"], selectors=["SEL"]
        )
    ]
    assert commands["foo_features"].uses == ["DPTR", "CDW10"]
    assert commands["foo_features"].delegated == [
        Delegation(fields=[f"CDW{n}" for n in range(11, 16)], selectors=["FID"])
    ]
    assert commands["foo_directive_send"].uses == ["DPTR", "CDW10", "CDW11"]
    assert commands["foo_directive_send"].delegated == [
        Delegation(fields=["CDW12", "CDW13"], selectors=["DTYPE", "DOPER"])
    ]


def test_a_command_whose_section_states_no_uses_uses_what_its_figures_lay_out():
    """
    NVM 1.3 states no fields that Read uses; its figures lay out MPTR, DPTR, ELBTU in
    Command Dword 3, and Command Dwords 10 to 15. A dword of only reserved fields, or of
    a field that is not used, as DPTR of SLM 1.3 Memory Fill, is not used. A merge
    keeps the uses that a section states.
    """

    from senfd.documents.spec import merge

    opcodes = figure_of(
        1,
        "Opcodes for Foo Commands",
        ("Combined Opcode", "Command"),
        ("02h", "Foo Read"),
    )
    figures = [
        figure_of(
            2,
            "Foo Read - Data Pointer",
            ("Bits", "Description"),
            ("127:00", "Data Pointer (DPTR): Where data goes."),
        ),
        figure_of(
            3,
            "Foo Read - Command Dword 2 and Command Dword 3",
            ("Bits", "Description"),
            ("63:48", "Foo Upper (FU): The upper bits."),
            ("47:00", "Reserved"),
        ),
        figure_of(
            4,
            "Foo Read - Command Dword 10",
            ("Bits", "Description"),
            ("31:00", "Starting LBA (SLBA): The first."),
        ),
        figure_of(
            5,
            "Foo Read - Command Dword 13",
            ("Bits", "Description"),
            ("31:00", "Reserved"),
        ),
        figure_of(
            7,
            "Foo Read - Command Dword 14",
            ("Bits", "Description"),
            ("31:00", "Foo Ignored (FI): This field is not used."),
        ),
    ]
    spec = document_of(opcodes, *figures)
    read = spec.command_sets["foo"].commands["foo_read"]
    assert (read.uses, read.uses_stated) == (["CDW3", "DPTR", "CDW10"], False)

    stated = figure_of(
        6,
        "Foo Read - Command Dword 11",
        ("Bits", "Description"),
        ("31:00", "Foo Count (FC): The count."),
    )
    stated.mentions = ["The Foo Read command uses the Command Dword 11 field."]
    other = document_of(opcodes, stated, stem="other")
    merged = merge([spec, other]).command_sets["foo"].commands["foo_read"]
    assert (merged.uses, merged.uses_stated) == (["CDW11"], True)


def test_a_paragraph_stating_what_a_command_uses_is_a_mention_of_the_next_figure():
    from senfd.documents.plain import mentioning

    assert mentioning(
        [
            "The Foo Log command returns a buffer.",
            "The Foo Log command uses the Data Pointer and Command Dword 10 fields.",
            "Figure 12 shows the format.",
        ],
        12,
    ) == [
        "The Foo Log command uses the Data Pointer and Command Dword 10 fields.",
        "Figure 12 shows the format.",
    ]


def test_a_key_treats_io_as_one_word():
    """
    A key treats "I/O" as one word, as the identifiers of xNVMe do. The key of "Common
    I/O" is "common_io", and the keys of commands and columns follow the same rule.
    """

    from senfd.documents.spec import alias
    from senfd.normalize import slug

    assert alias("Common I/O") == "common_io"
    assert alias("Create I/O Completion Queue") == "create_io_completion_queue"
    assert alias("I/O Management Receive") == "io_management_receive"
    assert slug("I/O") == "io"
    assert alias("Read/Write Ratio") == "read_write_ratio"


def test_a_command_set_has_its_kind_and_the_csi_of_an_io_command_set():
    """
    The Common I/O commands of Base 2.4 Figure 645 are not a command set and have no
    CSI. Base 2.4 Figure 337 gives 03h to the Subsystem Local Memory Command Set
    specification, whose command set is "SLM". The command set of MI 2.2 Figure 151 is
    "PCIe Commands", without the mechanism it is used over, so that its key differs from
    the key of the PCIe transport.
    """

    from senfd.documents.spec import (
        Command,
        CommandSet,
        Entry,
        Source,
        SpecDocument,
        Values,
        command_set_kind,
        command_set_name,
        link_identifiers,
    )

    name = "PCIe Commands using an Out-of-Band Mechanism"
    assert command_set_name(name) == "PCIe Commands"
    base = "NVM Express Base Specification"
    slm = "NVM Express Subsystem Local Memory Command Set Specification"
    mi = "NVM Express Management Interface Specification"
    assert [
        command_set_kind("Common I/O", base),
        command_set_kind("Admin", base),
        command_set_kind("SLM", slm),
        command_set_kind("PCIe Commands", mi),
    ] == ["common_io", "admin", "io", "management_interface"]

    def listed(name, kind, document):
        source = Source(document=document, figure_nr=1)
        command = Command(name="Foo", opcode=1, source=source)
        return CommandSet(name=name, kind=kind, commands={"foo": command})

    document = SpecDocument()
    document.command_sets = {
        "common_io": listed("Common I/O", "common_io", base),
        "slm": listed("SLM", "io", slm),
    }
    document.values = [
        Values(
            kind="other",
            name="Command Set Identifiers",
            columns=["command_set_identifier_value", "description"],
            source=Source(document=base, figure_nr=337),
            entries=[
                Entry(value="03h", description="Foo", document=slm),
                Entry(value="04h", description="Bar", document=base),
            ],
        )
    ]
    link_identifiers(document)
    assert [(s.kind, s.identifier) for s in document.command_sets.values()] == [
        ("common_io", None),
        ("io", 3),
    ]


def test_a_feature_has_the_dwords_its_caption_names_it_by(tmp_path):
    spec = merge([spec_of(Path("example") / "example.docx", tmp_path)])

    feature = spec.features["foo_config"]
    assert feature.identifier == 0xC0
    assert [(d.lower, d.fields[1].acronym) for d in feature.sqe] == [(11, "FLVL")]


def test_a_log_page_has_its_identifier_and_its_structure(tmp_path):
    spec = merge([spec_of(Path("example") / "example.docx", tmp_path)])

    log_page = spec.log_pages["foo_statistics"]
    assert log_page.identifier == 0xC0
    assert log_page.structure.source.figure_nr is not None
    assert spec.log_pages["foo_events"].structure is None
    # A log page of a scope is laid out by the structure of the log page
    scoped = spec.log_pages["foo_statistics_namespace_scope"]
    assert scoped.structure.name == "Foo Statistics"


def test_a_command_gets_the_dwords_another_document_describes(tmp_path):
    example = spec_of(Path("example") / "example.docx", tmp_path / "a")
    other = spec_of(
        other_document(tmp_path, [("0000 00b", "01b", "81h", "Zap", "2.1")]),
        tmp_path / "b",
    )

    merged = merge([example, other])
    zap = merged.command_sets["bar"].commands["zap"]
    assert [(d.lower, d.fields[0].acronym) for d in zap.sqe] == [(10, "ZCNT")]
    assert "zap" not in merged.unassigned


def test_a_command_of_two_command_sets_has_the_dwords_of_both(tmp_path):
    """The same name in two command sets is the same command, as the base
    specification describes commands that a command set lists"""

    example = spec_of(Path("example") / "example.docx", tmp_path / "a")
    other = spec_of(
        other_document(tmp_path, [("0000 00b", "01b", "81h", "Ding", "2.1")]),
        tmp_path / "b",
    )

    merged = merge([example, other])
    bar_ding = merged.command_sets["bar"].commands["ding"]
    assert bar_ding.opcode == 0x81
    assert len(bar_ding.sqe) == len(merged.command_sets["foobar"].commands["ding"].sqe)


def test_dwords_of_no_command_are_a_diagnostic(tmp_path):
    spec = merge([spec_of(Path("example") / "example.docx", tmp_path)])

    said = [d.message for d in spec.diagnostics if d.code == "dwords-unassigned"]
    assert "example, 1.2, Figure 21, page 21: dwords 10:10 of zap, of no command" in (
        "\n".join(said)
    )
    assert "zap" in spec.unassigned


def test_the_merged_specification_is_written_by_the_command_line(tmp_path, monkeypatch):
    import senfd.cli

    docs = sorted(Path("example").glob("*.docx"))
    monkeypatch.setattr(
        "sys.argv", ["senfd", *map(str, docs), "--output", str(tmp_path)]
    )
    assert senfd.cli.main() == 0
    merged = json.loads(
        (tmp_path / "merged.spec.document.json").read_text(encoding="utf-8")
    )
    assert "foobar" in merged["command_sets"]


def test_a_directive_operation_is_an_operation_of_its_command(tmp_path):
    spec = merge([spec_of(Path("example") / "example.docx", tmp_path)])
    commands = spec.command_sets["admin"].commands

    (reset,) = commands["foo_directive_send"].operations
    assert (reset.name, reset.selectors) == ("Bar Reset", {"DTYPE": 1, "DOPER": 1})
    assert [(d.lower, d.fields[1].acronym) for d in reset.sqe] == [(12, "BRC")]

    (report,) = commands["foo_directive_receive"].operations
    assert report.structures == ["bar_report"]
    assert "bar_reset" not in spec.unassigned


def test_a_document_on_its_own_has_its_features_log_pages_and_diagnostics(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)

    assert spec.features["foo_config"].sqe
    assert spec.log_pages["foo_statistics"].structure
    assert any(d.code == "dwords-unassigned" for d in spec.diagnostics)


def test_a_merge_leaves_the_documents_it_merges_as_they_are(tmp_path):
    example = spec_of(Path("example") / "example.docx", tmp_path / "a")
    other = spec_of(
        other_document(tmp_path, [("0000 00b", "01b", "81h", "Zap", "2.1")]),
        tmp_path / "b",
    )
    before = (example.model_dump(), other.model_dump())

    merge([example, other])
    assert (example.model_dump(), other.model_dump()) == before


def test_two_figures_of_the_same_dwords_are_both_kept(tmp_path):
    """As the base specification and a command set specification both
    describe a dword of a command"""

    example = spec_of(Path("example") / "example.docx", tmp_path / "a")
    twice = example.model_copy(deep=True)
    twice.meta.stem = "again"
    for described in twice.dwords.values():
        for dwords in described:
            dwords.source.document = "again"

    merged = merge([example, twice])
    ding = merged.command_sets["foobar"].commands["ding"]
    assert sorted({d.source.document for d in ding.sqe if d.lower == 10}) == [
        "again",
        "example",
    ]


def test_a_caption_names_a_thing_by_its_name_initials_or_a_longer_name():
    from senfd.documents.spec import log_page_key, names_match

    assert names_match("HCTM", "Host Controlled Thermal Management")
    assert names_match("Arbitration & Command Processing", "Arbitration")
    assert not names_match("Foo", "Foo Config")
    assert names_match("FDP Events", "Flexible Data Placement Events")
    assert names_match("Key Value Config", "Key Value Configuration")
    assert not names_match("Key Value", "Key Value Configuration")
    assert log_page_key("Get Log Page - Foo Discovery Log Page") == "foo_discovery"
    assert log_page_key("Foo Information Log Entry") == "foo_information"
    assert log_page_key("Foo (Controller scope)") == "foo"


def test_values_that_are_not_what_they_must_be_are_errata_not_model(tmp_path):
    spec = merge([spec_of(Path("example") / "example.docx", tmp_path)])
    ring = spec.command_sets["foobar"].commands["ring"]

    errata = {(e.code, e.found) for e in spec.errata}
    assert ("range-outside", "64:00") in errata
    assert ("acronym", "R MODE") in errata
    assert ("opcode", "x") in errata
    assert ("gap", ", ".join(str(b) for b in range(8))) in errata
    assert not [e for e in spec.errata if e.found == "80h to FFh"]

    # The field one bit beyond its dwords ends at their last bit, the bad
    # acronym is not in the model
    (cdw14,) = [d for d in ring.sqe if d.lower == 14]
    assert [(f.acronym, f.upper, f.lower) for f in cdw14.fields] == [("RTL", 63, 0)]
    (cdw11,) = [d for d in ring.sqe if d.lower == 11]
    assert [(f.name, f.acronym) for f in cdw11.fields] == [("Ring Mode", None)]
    assert "zing" not in spec.command_sets["foobar"].commands

    # The bits the left out field had are its erratum, not a gap besides
    assert not [e for e in spec.errata if e.code == "gap" and "cdw14" in e.message]


def test_the_values_of_a_table_are_typed(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    (requirements,) = [v for v in spec.values if v.name == "Foo Feature"]
    by_name = {e.name or e.value: e for e in requirements.entries}

    mode = by_name["Foo Mode"]
    assert (mode.typed["identifier"].lower, mode.typed["identifier"].upper) == (
        0xC1,
        0xC3,
    )
    assert (mode.typed["io"].level, mode.typed["io"].footnotes) == ("M", [2])
    assert mode.typed["admin"].note == 3
    assert mode.typed["discovery"].reference == "Bar Specification"
    spare = by_name["Foo Spare"]
    assert (spare.typed["identifier"].lower, spare.typed["identifier"].upper) == (
        0xC4,
        0xC7,
    )
    assert [spare.typed[c].kind for c in ("io", "admin")] == [
        "reserved",
        "vendor_specific",
    ]

    (cns,) = [v for v in spec.values if v.kind == "cns_values"]
    assert cns.entries[0].typed["nsid"].flag is True

    # A value of no form its column holds is an erratum, and is not typed
    assert ("value", "Maybe") in {(e.code, e.found) for e in spec.errata}
    assert "io" not in by_name["Foo Odd"].typed


def test_fields_sharing_bytes_are_the_alternatives_of_a_union(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    (address,) = [st for st in spec.structures if st.name == "Foo Address"]

    assert [(f.range, f.union, f.alternative) for f in address.fields] == [
        ("00", None, None),
        ("01:01", None, None),
        ("17:02", 0, 0),
        ("05:02", 0, 1),
        ("17:06", 0, 1),
    ]


def test_a_field_s_values_select_the_operations_of_its_command(tmp_path):
    spec = merge([spec_of(Path("example") / "example.docx", tmp_path)])
    migrate = spec.command_sets["foobar"].commands["foo_migrate"]

    (cdw10,) = [d for d in migrate.sqe if d.lower == 10]
    select = cdw10.fields[1]
    assert [
        (v.value, v.typed["value"].lower, v.columns["om"]) for v in select.values
    ] == [
        ("0h", 0, "M"),
        ("1h", 1, "O"),
        ("2h", 2, "O"),
    ]
    assert [
        (o.name, o.selectors, [f.acronym for d in o.sqe for f in d.fields])
        for o in migrate.operations
    ] == [("Foo Pause", {"SEL": 0}, ["FPT"]), ("Foo Go", {"SEL": 1}, ["FGS"])]

    # The dwords of the command Ding are no operation of Foo Migrate
    assert spec.command_sets["foobar"].commands["ding"].sqe


def test_a_field_s_values_are_typed_by_a_value_column_named_after_it(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    migrate = spec.command_sets["foobar"].commands["foo_migrate"]

    (cdw12,) = [d for d in migrate.sqe if d.lower == 12]
    values = cdw12.fields[1].values
    assert [
        (v.value, v.typed["value"].lower, v.typed["value"].upper) for v in values
    ] == [
        ("000b", 0, 0),
        ("001b", 1, 1),
        ("010b to 111b", 2, 7),
    ]

    # The heading the values are under names none of them
    (cdw10,) = [d for d in migrate.sqe if d.lower == 10]
    assert "Foo Operations" not in [o.name for o in migrate.operations]


def test_fields_of_several_structures_in_a_table_are_no_union(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    (sizes,) = [st for st in spec.structures if st.name == "Foo Size Fields"]
    assert [f.union for f in sizes.fields] == [None, None]


def test_a_layout_of_bytes_and_bits_nests_the_bits_in_their_byte_range(tmp_path):
    """A header of bytes and bits, each byte range named by the heading row
    above it and merged down over a row for each range of its bits"""

    spec = spec_of(Path("example") / "example.docx", tmp_path)
    (baz,) = [st for st in spec.structures if st.name == "Baz Capabilities"]
    assert baz.unit == "bytes"
    assert [(f.range, f.name, f.unit, f.section) for f in baz.fields] == [
        ("31:00", "Baz Supported", "bytes", None),
        ("63:32", "Baz Enabled", "bytes", None),
        ("4095:64", "Reserved", "bytes", None),
    ]
    assert [[(b.range, b.acronym, b.unit) for b in f.fields] for f in baz.fields] == [
        [("255:02", None, "bits"), ("01", "ZS", "bits"), ("00", "RS", "bits")],
        [("255:02", None, "bits"), ("01", "ZE", "bits"), ("00", "RE", "bits")],
        [],
    ]


def test_the_unions_of_a_layout_and_those_nested_in_it_have_numbers_of_their_own():
    from senfd.documents.spec import ReadBits as Bits, number_unions

    def bits(range_, union, fields=()):
        return Bits(
            unit="bits", range=range_, union=union, alternative=0, fields=list(fields)
        )

    nested = [bits("1:0", 0), bits("1:0", 0)]
    fields = [bits("7:0", 0), bits("7:0", 0, nested)]
    number_unions(fields)
    assert [f.union for f in fields] == [0, 0]
    assert [f.union for f in nested] == [1, 1]


OPERATIONS = [
    ("heading", 1, "Alpha command"),
    (
        "Opcodes for Bar Command Set Commands",
        {
            "header": (
                "Function",
                "Data Transfer",
                "Combined Opcode",
                "Command",
                "Reference",
            ),
            "rows": [
                ("0000 00b", "01b", "81h", "Alpha", "1"),
                ("0000 01b", "01b", "82h", "Beta", "2"),
            ],
        },
    ),
    (
        "Alpha - Command Dword 10",
        {
            "header": ("Bits", "Description"),
            "rows": [
                (
                    "07:00",
                    (
                        "Select (SEL): The operation.",
                        {"header": ("Value", "Operation"), "rows": [("0h", "Create")]},
                    ),
                ),
            ],
        },
    ),
    ("heading", 2, "Create (Management Operation 0h)"),
    (
        "Create - Command Dword 11",
        {"header": ("Bits", "Description"), "rows": [("31:00", "Alpha Count (ACNT)")]},
    ),
    (
        "Make - Command Dword 12",
        {"header": ("Bits", "Description"), "rows": [("31:00", "Alpha Make (AMK)")]},
    ),
    ("heading", 1, "Beta command"),
    (
        "Beta - Command Dword 10",
        {
            "header": ("Bits", "Description"),
            "rows": [
                (
                    "07:00",
                    (
                        "Select (SEL): The operation.",
                        {"header": ("Value", "Operation"), "rows": [("0h", "Create")]},
                    ),
                ),
            ],
        },
    ),
]


def test_an_operation_takes_the_dwords_of_its_own_command_s_section(tmp_path):
    """Two commands each have a Create; the dwords are of the one whose
    section they are in, the order of the opcode table whatever, and dwords
    a section names after the operation are of it too"""

    toolbox = runpy.run_path("toolbox/example_docx.py")
    for order in (0, 1):
        figures = [list(f) if isinstance(f, tuple) else f for f in OPERATIONS]
        rows = OPERATIONS[1][1]["rows"]
        table = dict(OPERATIONS[1][1], rows=rows if order == 0 else rows[::-1])
        figures[1] = (OPERATIONS[1][0], table)
        path = tmp_path / f"order{order}" / "operations.docx"
        path.parent.mkdir()
        toolbox["write"](path, [tuple(f) for f in figures])
        spec = merge([spec_of(path, tmp_path / f"out{order}")])
        commands = spec.command_sets["bar"].commands

        (create,) = commands["alpha"].operations
        assert [(d.lower, d.fields[0].acronym) for d in create.sqe] == [
            (11, "ACNT"),
            (12, "AMK"),
        ]
        assert commands["beta"].operations == []


def test_an_operation_takes_no_dwords_of_another_document(tmp_path):
    example = spec_of(Path("example") / "example.docx", tmp_path / "a")
    toolbox = runpy.run_path("toolbox/example_docx.py")
    path = tmp_path / "docx" / "other.docx"
    path.parent.mkdir()
    toolbox["write"](
        path,
        [
            (
                "Foo Pause - Command Dword 12",
                {"header": ("Bits", "Description"), "rows": [("31:00", "Other (OTH)")]},
            )
        ],
    )
    merged = merge([example, spec_of(path, tmp_path / "b")])
    migrate = merged.command_sets["foobar"].commands["foo_migrate"]

    (pause,) = [o for o in migrate.operations if o.name == "Foo Pause"]
    assert [d.lower for d in pause.sqe] == [11]


def test_a_register_of_a_format_it_shares_is_named_by_its_section(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    (version,) = [st for st in spec.structures if st.title == "FOOVER - Foo Version"]

    assert (version.kind, version.offset) == ("register", 0x18)
    assert [f.acronym for f in version.fields] == ["FMJR", "FMNR"]


def test_a_table_of_values_keeps_the_scope_its_caption_confines_it_to(tmp_path):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    scoped = [
        (v.qualifier, v.scope)
        for v in spec.values
        if v.kind == "status_values" and v.qualifier == "Generic Command"
    ]

    assert ("Generic Command", "Foo Commands") in scoped
    assert ("Generic Command", "Foobar Command Set") in scoped


def test_fields_named_by_their_index_keep_their_offsets_with_rows_left_out(
    tmp_path,
):
    spec = spec_of(Path("example") / "example.docx", tmp_path)
    (table,) = [st for st in spec.structures if st.name == "Foo Table"]
    (results,) = [st for st in spec.structures if st.name == "Foo Results"]

    assert [(f.name, f.lower, f.upper) for f in table.fields][:3] == [
        ("Foo Slot 0 Descriptor", 0, 31),
        ("Foo Slot 1 Descriptor", 32, 63),
        ("Foo Slot 7 Descriptor", 224, 255),
    ]
    assert [f.acronym for f in results.fields] == ["FRC", "FFL", "FR1", "FR2", "FR5"]


def test_a_range_of_identifiers_may_give_the_h_once():
    typed = senfd.documents.spec.typed_of("86 to BFh")
    assert (typed.kind, typed.lower, typed.upper) == ("identifier", 0x86, 0xBF)


@pytest.mark.parametrize(
    "text, footnotes",
    [("n/a", []), ("N/A 2", [2]), ("n/a9", [9]), ("Not Applicable", [])],
)
def test_a_value_left_not_applicable_is_said_so_with_its_footnotes(text, footnotes):
    typed = senfd.documents.spec.typed_of(text)
    assert (typed.kind, typed.footnotes) == ("not_applicable", footnotes)


def test_a_column_of_flags_may_leave_a_row_not_applicable():
    """As Base 2.4, Figure 466, where a footnote marks "n/a"; and a value of no
    form the column holds stays an erratum"""

    values = senfd.documents.spec.Values(
        kind="requirements",
        columns=["field", "persistent"],
        entries=[
            senfd.documents.spec.Entry(
                value=field,
                value_column="field",
                name=field,
                columns={"persistent": said},
            )
            for field, said in (("F0", "Yes"), ("F1", "n/a9"), ("F2", "Maybe"))
        ],
        source=senfd.documents.spec.Source(document="example", figure_nr=1),
    )
    errata = senfd.documents.spec.type_values(values)
    assert [e.found for e in errata] == ["Maybe"]
    typed = values.entries[1].typed["persistent"]
    assert (typed.kind, typed.footnotes) == ("not_applicable", [9])


def test_a_column_of_sentences_is_text_whatever_its_name():
    values = senfd.documents.spec.Values(
        kind="requirements",
        columns=["field", "size_requirement"],
        entries=[
            senfd.documents.spec.Entry(
                value=f"F{n}",
                value_column="field",
                columns={"size_requirement": "The bytes of the output of the hash"},
            )
            for n in range(3)
        ],
        source=senfd.documents.spec.Source(document="example", figure_nr=1),
    )
    assert senfd.documents.spec.type_values(values) == []


def test_bits_beyond_the_bytes_holding_them_are_a_candidate_erratum():
    """A field of one byte whose nested bits run to bit 15, as "15:3 Reserved"
    under byte 362 of Base 2.4's Identify Controller"""

    from senfd.documents.spec import ReadBits as Bits, Source, checked

    source = Source(document="example", figure_nr=338)
    byte = Bits(
        unit="bytes",
        upper=362,
        lower=362,
        range="362",
        name="Restore Attributes",
        fields=[
            Bits(unit="bits", upper=15, lower=3, range="15:3", name="Reserved"),
            Bits(unit="bits", upper=2, lower=0, range="2:0", name="Supported"),
        ],
    )
    wide = byte.model_copy(update={"upper": 363, "range": "363:362"})
    kept, errata, _ = checked([byte, wide], None, source)
    assert [(e.code, e.found, e.message) for e in errata] == [
        (
            "range-outside",
            "15:3",
            "Field 15:3 Reserved: bit 15 beyond the 8 bits of byte 362",
        )
    ]
    assert [f.range for f in kept[0].fields] == ["2:0"]
    assert [f.range for f in kept[1].fields] == ["15:3", "2:0"]


def test_a_range_is_typed_and_text_that_is_none_is_a_candidate_erratum():
    """
    Examples are "(NUMENT-1)*32+63)" of Base 2.4 Figure 361, which closes a parenthesis
    that it never opened and is read without it, and "4*(N+1)+3: 4 * (N+4)" of Figure
    404, whose upper bound is below its lower bound for every N.
    """

    from senfd.documents.spec import ReadBits as Bits, Source, checked

    source = Source(document="example", figure_nr=361)
    fields = [
        Bits(unit="bytes", range="(n*32)-1:(n-1)*32", name="Entry"),
        Bits(unit="bytes", range="n/a", name="Open"),
        Bits(unit="bytes", range="(NUMENT-1)*32+63): ((NUMENT-1)*32+32)", name="Last"),
        Bits(unit="bytes", range="4*(N+1)+3: 4 * (N+4)", name="Exported"),
    ]
    kept, errata, _ = checked(fields, None, source)
    assert [(f.name, f.kind, f.formula, f.width) for f in kept] == [
        ("Entry", "formula", "32*n - 1:32*n - 32", 32),
        ("Open", "open", None, None),
        ("Last", "formula", "32*NUMENT + 31:32*NUMENT", 32),
    ]
    assert [(e.code, e.message) for e in errata] == [
        (
            "range",
            "Field (NUMENT-1)*32+63): ((NUMENT-1)*32+32) Last: "
            "'(NUMENT-1)*32+63)' has ')' after a whole value",
        ),
        (
            "range-reversed",
            "Field 4*(N+1)+3: 4 * (N+4) Exported: upper bound below the lower",
        ),
    ]


def test_bits_nested_in_a_formula_of_bytes_lie_within_its_width():
    from senfd.documents.spec import ReadBits as Bits, Source, checked

    entry = Bits(
        unit="bytes",
        range="(n*2)+1:(n*2)",
        name="Entry",
        fields=[Bits(unit="bits", range="16:00", name="Wide")],
    )
    kept, errata, _ = checked([entry], None, Source(document="example", figure_nr=1))
    assert [e.message for e in errata] == [
        "Field 16:00 Wide: bit 16 beyond the 16 bits of bytes (n*2)+1:(n*2)"
    ]
    # One bit beyond, the field ends at the last bit
    assert [(f.upper, f.lower) for f in kept[0].fields] == [(15, 0)]


def test_bytes_of_no_field_between_two_fields_are_a_gap_unless_rows_are_left_out():
    """As Identify Controller lists Power State Descriptors 0 to 2, then
    "...", then 31; a table of bits lists the highest first"""

    from senfd.documents.spec import Bits, Source, uncovered

    source = Source(document="example", figure_nr=338)

    def span(rng, name, elided=False):
        upper, _, lower = rng.partition(":")
        return Bits(
            unit="bytes",
            range=rng,
            name=name,
            role="field",
            kind="span",
            upper=int(upper),
            lower=int(lower or upper),
            width=int(upper) - int(lower or upper) + 1,
            elided=elided,
        )

    entries = [span("31:00", "Entry 0"), span("63:32", "Entry 1")]
    left_out = entries + [span("127:96", "Entry 3", elided=True)]
    assert uncovered(left_out, "bytes", source) == []
    formula = Bits(
        unit="bytes",
        range="N+3:N",
        role="field",
        kind="formula",
        formula="N + 3:N",
        name="Entry N",
    )
    assert (
        uncovered(entries + [formula, span("199:196", "Last")], "bytes", source) == []
    )

    (gap,) = uncovered(entries + [span("127:96", "Entry 3")], "bytes", source)
    assert (gap.code, gap.message) == (
        "layout-gap",
        "Bytes 64 to 95 are of no field, before 127:96 Entry 3",
    )
    highest_first = [span("31:16", "High"), span("15:14", "Mid", elided=True)]
    assert uncovered(highest_first + [span("07:00", "Low")], "bits", source)[
        0
    ].message == ("Bits 8 to 13 are of no field, before 15:14 Mid")
    assert (
        uncovered([span("31:16", "High"), span("15:14", "Mid")], "bits", source) == []
    )
    (one,) = uncovered([span("00", "A"), span("02", "B")], "bytes", source)
    assert one.message == "Byte 1 is of no field, before 02 B"
    # Fields sharing bytes, as alternatives, leave none
    union = [span("15:00", "IPv6"), span("03:00", "IPv4"), span("31:16", "Port")]
    assert uncovered(union, "bytes", source) == []


def test_a_field_is_made_with_what_it_needs_or_is_left_out():
    """A name, or the place it holds; a row giving neither makes no field"""

    from senfd.documents.spec import ReadBits as Bits, Source, checked

    source = Source(document="example", figure_nr=49)

    def bytes_of(rng, name=None, description=""):
        return Bits(unit="bytes", range=rng, name=name, description=description)

    kept, errata, unnamed = checked(
        [
            bytes_of("03:00", "Foo"),
            bytes_of("07:04", description="Reserved for future use."),
            bytes_of("11:08", description="Most significant 16 bits of the LBST"),
            bytes_of("n/a", description="These bytes have no equivalent."),
            bytes_of("15:12", description="Bus Master Enable (BME"),
        ],
        None,
        source,
    )
    assert [(f.name, f.role, f.description) for f in kept] == [
        ("Foo", "field", ""),
        ("Reserved", "reserved", "Reserved for future use."),
        ("Most significant 16 bits of the LBST", "field", ""),
    ]
    assert errata == []
    assert unnamed == [
        "Field n/a: no name in 'These bytes have no equivalent.'",
        "Field 15:12: no name in 'Bus Master Enable (BME'",
    ]


def test_only_a_figure_laying_out_the_whole_of_something_must_cover_it(tmp_path):
    """A figure of some fields, as those a reference value is given for, is
    of the kind "other" by its caption, and leaves the rest out on purpose"""

    from senfd.documents.normalized import Layout, LayoutField, NormalizedFigure
    from senfd.documents.spec import add_figure
    from senfd.normalize import Subject, parse_range

    def errata_of(kind):
        fields = [
            LayoutField(range=parse_range("bytes", "05:02"), name="NMR"),
            LayoutField(range=parse_range("bytes", "31:16"), name="Reserved"),
        ]
        figure = NormalizedFigure(
            figure_nr=33,
            caption="Foo",
            subject=Subject(kind=kind, name="Foo"),
            layout=Layout(unit="bytes", fields=fields),
        )
        document = SpecDocument()
        add_figure(document, figure, "example")
        return [(e.code, e.message) for e in document.errata]

    assert errata_of("data_structure") == [
        ("layout-gap", "Bytes 6 to 15 are of no field, before 31:16 Reserved")
    ]
    assert errata_of("other") == []


def test_an_acronym_left_open_is_the_fields_and_a_candidate_erratum(tmp_path):
    """The field has the acronym the document means, and the authors are told
    of the parenthesis that is not closed"""

    toolbox = runpy.run_path("toolbox/example_docx.py")
    path = tmp_path / "docx" / "open.docx"
    path.parent.mkdir()
    table = {
        "header": ("Bits", "Name"),
        "rows": [("03", "Foo Slave Enable (FSE)"), ("02", "Foo Master Enable (FME")],
    }
    toolbox["write"](path, [("Offset 04h: FOO - Foo", table)])
    spec = spec_of(path, tmp_path)

    (structure,) = spec.structures
    assert [(f.range, f.name, f.acronym) for f in structure.fields] == [
        ("03", "Foo Slave Enable", "FSE"),
        ("02", "Foo Master Enable", "FME"),
    ]
    assert [(e.code, e.message, e.found, e.source.figure_nr) for e in spec.errata] == [
        (
            "acronym",
            "Field 02 Foo Master Enable: the parenthesis of its acronym 'FME' "
            "is not closed",
            "FME",
            1,
        )
    ]
    assert [d.code for d in spec.diagnostics] == []


def values_of_table(header, *rows):
    """The table of values senfd makes of a figure of 'header' and 'rows'"""

    from senfd.documents.normalized import normalize_figure
    from senfd.documents.plain import Figure
    from senfd.documents.spec import add_figure
    from senfd.tables import Cell, Row, Table

    texts = [("Figure 1: Foo Kinds",), header, *rows]
    table = Table(rows=[Row(cells=[Cell(text=t) for t in row]) for row in texts])
    figure = Figure(
        figure_nr=1, caption="Figure 1: Foo Kinds", description="Foo Kinds", table=table
    )
    document = SpecDocument()
    add_figure(document, normalize_figure(figure, []), "example")
    (values,) = document.values
    return values


def test_the_value_of_an_entry_is_its_code_whatever_the_header_of_the_column():
    """A table listing things in its first column and their codes in a column
    of a header senfd has no name for: the code is the value, and what the
    first column lists is the name"""

    values = values_of_table(
        ("Foo", "Kind Designator", "Definition"),
        ("Header", "N/A", "What the foos begin with."),
        ("Ding Foo", "1h", "A foo that dings."),
        ("Ring Foo", "2h", "A foo that rings."),
    )
    assert [(e.value, e.value_column, e.name) for e in values.entries] == [
        ("N/A", "kind_designator", "Header"),
        ("1h", "kind_designator", "Ding Foo"),
        ("2h", "kind_designator", "Ring Foo"),
    ]
    assert values.entries[1].columns == {}
    assert values.entries[1].description == "A foo that dings."


def test_the_code_of_an_entry_is_the_one_no_other_entry_has():
    """Of the columns of codes, as the parts an opcode is combined from, the
    value is in the one whose codes differ entry by entry; the column of
    names is the name"""

    values = values_of_table(
        ("Foo Name", "Function", "Direction", "Combined Opcode 2", "Foo Description"),
        ("DingReq", "0000000b", "0b", "00h", "Ding Request: asks for a ding"),
        ("DingResp", "0000000b", "1b", "01h", "Ding Response: answers it"),
        ("RingReq", "0000001b", "0b", "02h", "Ring Request: asks for a ring"),
    )
    assert [(e.value, e.value_column, e.name) for e in values.entries] == [
        ("00h", "opcode", "DingReq"),
        ("01h", "opcode", "DingResp"),
        ("02h", "opcode", "RingReq"),
    ]
    assert values.entries[0].columns == {
        "function": "0000000b",
        "direction": "0b",
        "foo_description": "Ding Request: asks for a ding",
    }


def test_an_offset_an_expression_goes_on_from_is_a_code():
    """A table of registers by where they start, the later ones at an offset
    counted from the first: the start is the value, the symbol a column"""

    values = values_of_table(
        ("Start", "End", "Symbol", "Name"),
        ("1000h", "1003h", "F0DBL", "Foo 0 Doorbell"),
        (
            "1000h + (1 * (4 << F.STRD))",
            "1003h + (1 * (4 << F.STRD))",
            "F1DBL",
            "Foo 1",
        ),
    )
    assert [(e.value, e.value_column, e.name) for e in values.entries] == [
        ("1000h", "start", "Foo 0 Doorbell"),
        ("1000h + (1 * (4 << F.STRD))", "start", "Foo 1"),
    ]
    assert values.entries[0].columns == {"end": "1003h", "symbol": "F0DBL"}


def test_a_command_is_the_name_of_the_opcode_a_table_gives_it():
    values = values_of_table(
        ("Command", "Opcode", "Foo Support Requirements"),
        ("Ding", "01h", "M"),
        ("Ring", "02h", "O"),
    )
    assert [(e.value, e.name) for e in values.entries] == [
        ("01h", "Ding"),
        ("02h", "Ring"),
    ]


def test_columns_of_codes_that_repeat_are_no_value():
    """The parts of a version are codes of more than one entry, the major
    part here, so that the minor part differing entry by entry is no code of
    the entry either; the entry is by its first column, as in a table of no
    codes"""

    values = values_of_table(
        ("Foo Versions", "MJR Field", "MNR Field"),
        ("Foo 1.0", "1h", "0h"),
        ("Foo 1.1", "1h", "1h"),
        ("Foo 1.2", "1h", "2h"),
    )
    assert [(e.value, e.value_column, e.name) for e in values.entries] == [
        ("Foo 1.0", "foo_versions", None),
        ("Foo 1.1", "foo_versions", None),
        ("Foo 1.2", "foo_versions", None),
    ]


def test_the_column_combining_the_codes_of_others_is_the_value():
    values = values_of_table(
        ("07:02", "01:00", "Combined Foo Type", "Command"),
        ("0000 00b", "00b", "00h", "Ding"),
        ("0000 00b", "01b", "01h", "Ring"),
        ("0000 01b", "00b", "04h", "Sing"),
    )
    assert [(e.value, e.value_column, e.name) for e in values.entries] == [
        ("00h", "combined_foo_type", "Ding"),
        ("01h", "combined_foo_type", "Ring"),
        ("04h", "combined_foo_type", "Sing"),
    ]


def test_an_entry_named_by_its_description_keeps_the_code_as_its_value():
    """Where some descriptions begin with a name and others do not, the value
    of every entry is the code, not the name of those that have one"""

    values = values_of_table(
        ("Foo Identifier List", "Description"),
        ("00h", "Default Foo: The foo as made."),
        ("01h", "A foo of no name."),
        ("02h to FFh", "Reserved"),
    )
    assert [(e.value, e.value_column, e.name) for e in values.entries] == [
        ("00h", "foo_identifier_list", "Default Foo"),
        ("01h", "foo_identifier_list", None),
        ("02h to FFh", "foo_identifier_list", "Reserved"),
    ]


def test_an_entry_takes_its_name_from_the_first_column():
    """A table with names in its first column and codes in a column whose
    header marks it as values, for example "Directive" and "Directive Type
    Value". Each entry is named by its first column."""

    values = values_of_table(
        ("Foo", "Foo Type Value", "Reference"),
        ("Ding", "00h", "1.2"),
        ("Ring", "01h", "1.3"),
        ("Sing", "0Fh", ""),
    )
    assert [(e.value, e.value_column, e.name) for e in values.entries] == [
        ("00h", "foo_type_value", "Ding"),
        ("01h", "foo_type_value", "Ring"),
        ("0Fh", "foo_type_value", "Sing"),
    ]
    assert values.entries[0].columns == {"reference": "1.2"}


def figure_of(number, caption, header, *rows):
    """A figure of a table of 'header' and 'rows', as the documents have it"""

    from senfd.documents.plain import Figure
    from senfd.tables import Cell, Row, Table

    texts = [(f"Figure {number}: {caption}",), header, *rows]
    cells = [[t if isinstance(t, Cell) else Cell(text=t) for t in row] for row in texts]
    return Figure(
        figure_nr=number,
        caption=f"Figure {number}: {caption}",
        description=caption,
        table=Table(rows=[Row(cells=row) for row in cells]),
    )


def document_of(*figures, stem="example"):
    """The specification document senfd makes of 'figures'"""

    from senfd.documents.normalized import normalize_figure
    from senfd.documents.spec import add_figure, resolve

    document = SpecDocument()
    document.meta.stem = stem
    for figure in figures:
        add_figure(document, normalize_figure(figure, []), stem)
    return resolve(document)


FOO_TYPES = (
    ("Foo Types", ("Value", "Definition"))
    + (("0h", "Ding: A foo that dings."),)
    + (("1h", "Ring: A foo that rings."), ("2h to Fh", "Reserved"))
)
BAR_KINDS = ("Bar Kinds", ("Value", "Definition")) + (
    ("0h", "Sing: A bar that sings."),
    ("1h to Fh", "Reserved"),
)


def test_a_field_is_linked_to_the_table_of_values_named_for_it():
    """CNS of Identify lists no values and says "Refer to Figure 336". CSI
    refers to that figure and to the figure of the Command Set Identifiers.
    Each field is linked to the table named for it."""

    spec = document_of(
        figure_of(
            1,
            "Foo Data Structure",
            ("Bits", "Description"),
            ("15:12", "Foo Type (FTYPE): The type of the foo. Refer to Figure 2 ."),
            (
                "11:08",
                "Bar Kind (BK): This field is foo type specific (refer to "
                "Figure 2). The kinds are listed in Figure 3.",
            ),
            ("07:05", "Foo Level (FL): The level, for the types of Figure 2."),
            ("04", "Bar Kind Enable (BKE): Enables the kinds of Figure 3."),
            ("03:00", "Foo Count (FC): The number of foos, of no Figure 9."),
        ),
        figure_of(2, *FOO_TYPES),
        figure_of(3, *BAR_KINDS),
    )
    (structure,) = spec.structures
    links = {
        f.acronym: f.values_in.figure_nr if f.values_in else None
        for f in structure.fields
    }

    # Foo Level is of another name, and Bar Kind Enable of one bit only
    assert links == {"FTYPE": 2, "BK": 3, "FL": None, "BKE": None, "FC": None}
    assert structure.fields[0].values_in == spec.values[0].source


def test_a_field_that_lists_its_values_is_not_linked_to_a_table():
    from senfd.tables import Cell, Row, Table

    values = Table(
        rows=[
            Row(cells=[Cell(text=t) for t in row])
            for row in (("Value", "Definition"), ("0h", "Ding"), ("1h", "Ring"))
        ]
    )
    described = Cell(text="Foo Type (FTYPE): Refer to Figure 2.", tables=[values])
    spec = document_of(
        figure_of(
            1, "Foo Data Structure", ("Bits", "Description"), ("03:00", described)
        ),
        figure_of(2, *FOO_TYPES),
    )
    (field,) = spec.structures[0].fields

    assert [v.value for v in field.values] == ["0h", "1h"]
    assert field.values_in is None


def test_a_field_is_linked_to_the_table_of_its_own_document():
    """Two documents each have a Figure 2. A field is linked to the Figure 2
    of its own document, and the link is made again when the documents are
    merged."""

    layout = figure_of(
        1,
        "Foo Data Structure",
        ("Bits", "Description"),
        ("03:00", "Foo Type (FTYPE): Refer to Figure 2."),
    )
    first = document_of(layout, figure_of(2, *FOO_TYPES), stem="first")
    second = document_of(figure_of(2, *FOO_TYPES), stem="second")
    merged = merge([second, first])
    again = SpecDocument.model_validate_json(merged.to_json())

    for spec in (merged, again):
        (field,) = spec.structures[0].fields
        assert (field.values_in.document, field.values_in.figure_nr) == ("first", 2)


FOO_FORMAT = (
    "Foo Format Data Structure",
    ("Bits", "Description"),
    ("31:16", "Reserved"),
    ("15:00", "Foo Size (FS)"),
)


def test_numbered_fields_with_rows_left_out_are_an_array():
    """Identify Namespace lists LBAF0, LBAF1, "..." and LBAF63, each
    "defined in Figure 125". Identify I/O Command Set lists IOCSC0 to
    IOCSC511, each "an I/O Command Set Vector", a structure whose caption
    does not call it a data structure."""

    from senfd.documents.spec import Array

    spec = document_of(
        figure_of(
            1,
            "Foo List Data Structure",
            ("Bytes", "Description"),
            ("03:00", "Number of Foo Formats (NFF)"),
            (
                "07:04",
                "Foo Format 0 Support (FF0): The Foo Format is defined in "
                "Figure 2. More of it is in Figure 3.",
            ),
            ("11:08", "Foo Format 1 Support (FF1): Defined in Figure 2."),
            ("...", ""),
            ("35:32", "Foo Format 7 Support (FF7): Defined in Figure 2."),
            ("43:36", "Bar Set 0 (BS0): This field contains a Bar Vector."),
            ("51:44", "Bar Set 1 (BS1): This field contains a Bar Vector."),
            ("...", ""),
            ("67:60", "Bar Set 3 (BS3)"),
            ("75:68", "Bar Vector Count (BVC): How many a Bar Vector holds."),
        ),
        figure_of(2, *FOO_FORMAT),
        figure_of(
            3,
            "Foo Format Extension Data Structure",
            ("Bits", "Description"),
            ("63:00", "Foo Extension (FE)"),
        ),
        figure_of(
            4,
            "Bar Vector",
            ("Bits", "Description"),
            ("63:01", "Reserved"),
            ("00", "Bar Enabled (BE)"),
        ),
    )
    fields = {f.acronym: f for f in spec.structures[0].fields}
    formats = dict(
        name="Foo Format Support", acronym="FF", first=0, count=8, stride=4, lower=4
    )

    assert fields["FF0"].array == Array(index=0, **formats)
    assert fields["FF7"].array == Array(index=7, **formats)
    assert fields["BS3"].array == Array(
        name="Bar Set", acronym="BS", index=3, first=0, count=4, stride=8, lower=36
    )
    assert fields["NFF"].array is None and fields["BVC"].array is None
    # Of the figures FF0 names, the structure of 4 bytes lays it out; the
    # entries of BS have the structure that their descriptions name, BS3 too
    linked = {
        a: f.structure.figure_nr if f.structure else None for a, f in fields.items()
    }
    assert linked == {
        "NFF": None,
        "FF0": 2,
        "FF1": 2,
        "FF7": 2,
        "BS0": 4,
        "BS1": 4,
        "BS3": 4,
        "BVC": None,
    }
    assert [(s.name, s.kind) for s in spec.structures][2:] == [
        ("Foo Format Extension", "data_structure"),
        ("Bar Vector", "data_structure"),
    ]


def test_an_array_whose_last_entry_is_given_by_a_formula_has_no_count():
    spec = document_of(
        figure_of(
            1,
            "Foo List Data Structure",
            ("Bytes", "Description"),
            ("07:00", "Number of Entries (NUMENT)"),
            ("15:08", "Entry 0"),
            ("23:16", "Entry 1"),
            ("...", ""),
            ("(NUMENT*8)+7:(NUMENT*8)", "Entry NUMENT-1"),
        )
    )
    arrays = [f.array for f in spec.structures[0].fields]

    assert arrays[0] is None
    assert [
        (a.name, a.index, a.first, a.count, a.stride, a.lower) for a in arrays[1:]
    ] == [
        ("Entry", 0, 0, None, 8, 8),
        ("Entry", 1, 0, None, 8, 8),
        ("Entry", None, 0, None, 8, 8),
    ]


def test_numbered_fields_at_the_wrong_offsets_are_not_an_array():
    """With entries of 4 bytes from byte 0, entry 7 is at byte 28, not 36.
    Fields with different names and rows left out between them are not an
    array either."""

    spec = document_of(
        figure_of(
            1,
            "Foo List Data Structure",
            ("Bytes", "Description"),
            ("03:00", "Foo 0 (F0)"),
            ("07:04", "Foo 1 (F1)"),
            ("...", ""),
            ("39:36", "Foo 7 (F7)"),
            ("43:40", "Bar Low (BL1)"),
            ("...", ""),
            ("51:48", "Baz High (BH2)"),
        )
    )

    assert [f.array for f in spec.structures[0].fields] == [None] * 5


def test_a_field_with_its_own_subfields_is_not_linked_to_a_structure():
    """LBAF0 of the Exported Controller Configuration State lays out the
    fields of an LBA Format in its own description."""

    from senfd.tables import Cell, Row, Table

    nested = Table(
        rows=[
            Row(cells=[Cell(text=t) for t in row])
            for row in (FOO_FORMAT[1], *FOO_FORMAT[2:])
        ]
    )
    described = Cell(text="Foo Format 0 (FF0): As in Figure 2.", tables=[nested])
    spec = document_of(
        figure_of(
            1,
            "Foo State",
            ("Bytes", "Description"),
            ("03:00", described),
            ("07:04", "Foo Format Kept (FFK): A format, as in Figure 2."),
        ),
        figure_of(2, *FOO_FORMAT),
    )
    laid_out, kept = spec.structures[0].fields

    assert [f.acronym for f in laid_out.fields] == [None, "FS"]
    assert laid_out.structure is None
    assert kept.structure == spec.structures[1].source
    assert spec.structures[0].kind == "other"


def test_an_unnamed_row_with_a_nested_table_is_named_after_its_range():
    """A byte that the figure gives no name, with a table of its bits in its
    cell. The row is not a heading of the rows below it, and the field is
    named after its range, so the fields of its bits are in the data
    model."""

    from senfd.tables import Cell, Row, Table

    bits = Table(
        rows=[
            Row(cells=[Cell(text=t) for t in row])
            for row in (
                ("Bits", "Description"),
                ("07:01", "Reserved"),
                ("00", "Foo Active (FA): Whether the foo is active."),
            )
        ]
    )
    spec = document_of(
        figure_of(
            1,
            "Foo Descriptor Data Structure",
            ("Bytes", "Description"),
            ("00", Cell(text="", tables=[bits])),
            ("02:01", Cell(text="", tables=[bits])),
            ("03", "Foo Type (FT)"),
        )
    )
    fields = spec.structures[0].fields

    assert [(f.range, f.name, f.section) for f in fields] == [
        ("00", "Byte 00", None),
        ("02:01", "Bytes 02:01", None),
        ("03", "Foo Type", None),
    ]
    assert [(f.range, f.acronym) for f in fields[0].fields] == [
        ("07:01", None),
        ("00", "FA"),
    ]
    assert [d.code for d in spec.diagnostics] == []


def table_of(*rows):
    """A table of 'rows', a cell given as text or as a cell"""

    from senfd.tables import Cell, Row, Table

    return Table(
        rows=[
            Row(cells=[c if isinstance(c, Cell) else Cell(text=c) for c in row])
            for row in rows
        ]
    )


def holding(text, *tables, merged=None):
    """A cell of 'text' holding 'tables'"""

    from senfd.tables import Cell

    return Cell(text=text, tables=list(tables), merged=merged)


def foo_receive():
    """Command Dword 13 of Foo Receive, as that of Zone Management Receive
    and Zone Management Send: fields whose cells hold a table by the value
    of Foo Action, the field of bits 07:00"""

    options = table_of(
        ("Value", "Definition"),
        ("0h", "List all foos."),
        ("1h", "List the idle foos."),
        ("2h to FFh", "Reserved"),
    )
    lifetime = table_of(("Value", "Definition"), ("0h", "No estimate"), ("1h", "Short"))
    managed = table_of(
        ("Bits", "Description"),
        ("07:06", "Reserved"),
        ("05:00", holding("Foo Lifetime (FL): An estimate.", lifetime)),
    )
    partial = "Partial Ding (PD): If this bit is set to '1', the ding is partial."
    return figure_of(
        1,
        "Foo Receive \u2013 Command Dword 13",
        ("Bits", "Description"),
        ("31:25", "Reserved"),
        (
            "24:17",
            holding(
                "Foo Management (FM): Attributes of the action.",
                table_of(
                    ("Foo Action", "Definition"),
                    ("Ding", holding("", managed)),
                    ("All other values", "Reserved"),
                ),
            ),
        ),
        (
            "16",
            holding(
                "Foo Action Specific Features (FASF):",
                table_of(
                    ("Foo Action", "Definition"),
                    ("Ding", partial),
                    ("Loud Ding", holding(partial, merged="up")),
                    ("All others", "Reserved"),
                ),
            ),
        ),
        (
            "15:08",
            holding(
                "Foo Action Specific (FAS):",
                table_of(
                    ("Foo\nAction", "Description"),
                    ("Ding", holding("Ding Options:", options)),
                    ("Loud\nDing", holding("Ding Options:", merged="up")),
                    ("Ring", "A sentence that names nothing."),
                    ("All other values", "Reserved"),
                ),
            ),
        ),
        (
            "07:00",
            holding(
                "Foo Action (FA):",
                table_of(
                    ("Value", "Definition"),
                    ("00h", "Ding: Dings."),
                    ("01h", "Loud Ding: Dings loudly."),
                    ("02h", "Ring: Rings."),
                    ("03h to FFh", "Reserved"),
                ),
            ),
        ),
    )


def test_a_table_headed_by_the_value_of_another_field_gives_the_cases():
    """
    The table of PID in CP 1.3 Figure 42 is headed "PIT Value", and PIT is a field of
    Figure 40, another dword of the command. The rows are cases of PID and not values of
    PID. CSS of Base 2.4 Figure 366 names the values of CSEL of Figure 365 in place of
    their codes. EEID of Figure 257 is headed "OTYP Field Value" and lists more than one
    code in a row, and DLEN of MI 2.2 Figure 109 has its maximum by DFORMAT. BIR of
    TBIR in PCIe 1.4 Figure 45 is the field itself, and its rows are values.
    """

    from senfd.documents.spec import merge

    def field(text, *rows):
        return holding(text, table_of(*rows))

    opcodes = figure_of(
        1,
        "Opcodes for Admin Commands",
        ("Opcode", "Command"),
        ("85h", "Foo Load"),
    )
    control = figure_of(
        40,
        "Foo Load \u2013 Command Dword 10",
        ("Bits", "Description"),
        (
            "31:28",
            field(
                "Foo Identifier Type (FIT):",
                ("Value", "Definition"),
                ("000b", "Not used"),
                ("001b", "Unique"),
            ),
        ),
        (
            "27:24",
            field("Foo Offset (TFOR):", ("FOR Value", "BAR Offset"), ("0h", "10h")),
        ),
        ("23:00", "Reserved"),
    )
    identifier = figure_of(
        42,
        "Foo Load \u2013 Command Dword 12",
        ("Bits", "Description"),
        (
            "31:16",
            field(
                "Foo Identifier (FID):",
                ("FIT Value", "Foo Identifier Definition"),
                ("000b", "Reserved"),
                ("001b", "Foo Unique ID (FUID): The unique identifier."),
                ("All Others", "Reserved"),
            ),
        ),
        (
            "15:08",
            field(
                "Foo Specific (FSP):",
                ("FIT field", "Definition"),
                ("Unique", "Foo Index: The index."),
            ),
        ),
        (
            "07:00",
            field(
                "Foo Length (FLEN):",
                ("FIT Field Value", "Maximum Value"),
                ("00h, 01h, and 04h", "4 KiB"),
            ),
        ),
    )
    spec = merge([document_of(opcodes, control, identifier)])
    (command,) = spec.command_sets["admin"].commands.values()
    fields = {f.acronym: f for dwords in command.sqe for f in dwords.fields}

    by_code, by_name, bounded = (fields[a] for a in ("FID", "FSP", "FLEN"))
    assert [f.values for f in (by_code, by_name, bounded)] == [[], [], []]
    assert [
        ([w.value for w in c.when], c.otherwise, c.name, c.acronym, c.role)
        for c in by_code.cases
    ] == [
        ([0], False, "Reserved", None, "reserved"),
        ([1], False, "Foo Unique ID", "FUID", "field"),
        ([], True, "Reserved", None, "reserved"),
    ]
    assert {(c.selector, c.selector_in.figure_nr) for c in by_code.cases} == {
        ("FIT", 40)
    }
    assert [w.value for w in by_name.cases[0].when] == [1]
    (bound,) = bounded.cases
    assert [w.value for w in bound.when] == [0, 1, 4]
    assert (bound.name, bound.description) == (None, "Maximum Value: 4 KiB")
    assert fields["TFOR"].cases == []
    assert [v.value for v in fields["TFOR"].values] == ["0h"]


def test_a_table_headed_by_another_field_gives_the_cases():
    """ZRAS of Zone Management Receive is the Reporting Options, with their
    values, when ZRA is Report Zones or Extended Report Zones, and reserved
    for all other values. The rows are not values of ZRAS."""

    spec = document_of(foo_receive())
    fields = {f.acronym: f for f in spec.dwords["foo_receive"][0].fields}
    specific = fields["FAS"]
    ding, ring, others = specific.cases

    assert specific.values == []
    assert (ding.selector, ding.otherwise, ding.name, ding.role) == (
        "FA",
        False,
        "Ding Options",
        "field",
    )
    assert [(w.name, w.value) for w in ding.when] == [("Ding", 0), ("Loud Ding", 1)]
    assert [(v.value, v.name, v.description) for v in ding.values] == [
        ("0h", None, "List all foos."),
        ("1h", None, "List the idle foos."),
        ("2h to FFh", "Reserved", ""),
    ]
    assert ding.values[0].typed["value"].lower == 0
    assert (ring.name, ring.description, [w.value for w in ring.when]) == (
        None,
        "A sentence that names nothing.",
        [2],
    )
    assert (others.otherwise, others.when, others.name, others.role) == (
        True,
        [],
        "Reserved",
        "reserved",
    )
    # The values of the field deciding the cases are its own
    assert [v.value for v in fields["FA"].values][:2] == ["00h", "01h"]
    assert fields["FA"].cases == []


def test_a_case_has_the_name_and_the_layout_of_the_field():
    """ZSASO of Zone Management Send is ZRWA Allocation (ZRWAA) when ZSA is
    Open Zone, and ZM has the Data Lifetime in its bits 05:00."""

    spec = document_of(foo_receive())
    fields = {f.acronym: f for f in spec.dwords["foo_receive"][0].fields}
    partial, others = fields["FASF"].cases
    managed, _ = fields["FM"].cases

    assert (partial.name, partial.acronym, partial.description) == (
        "Partial Ding",
        "PD",
        "If this bit is set to '1', the ding is partial.",
    )
    assert [(w.name, w.value) for w in partial.when] == [("Ding", 0), ("Loud Ding", 1)]
    assert (others.otherwise, others.role) == (True, "reserved")
    assert fields["FASF"].values == [] and fields["FM"].values == []
    assert (managed.name, [w.value for w in managed.when]) == (None, [0])
    assert [(f.range, f.name, f.acronym, f.role) for f in managed.fields] == [
        ("07:06", "Reserved", None, "reserved"),
        ("05:00", "Foo Lifetime", "FL", "field"),
    ]
    assert [v.value for v in managed.fields[1].values] == ["0h", "1h"]


def test_a_table_not_headed_by_another_field_gives_values():
    """A table of two columns whose first header names no field of the
    layout remains the values of its field, whatever its rows hold."""

    spec = document_of(
        figure_of(
            1,
            "Foo Receive \u2013 Command Dword 13",
            ("Bits", "Description"),
            (
                "31:08",
                holding(
                    "Foo Kind (FK):",
                    table_of(("Bar Action", "Definition"), ("Ding", "Dings.")),
                ),
            ),
            ("07:00", "Foo Action (FA)"),
        )
    )
    kind = spec.dwords["foo_receive"][0].fields[0]

    assert kind.cases == []
    assert [(v.value, v.description) for v in kind.values] == [("Ding", "Dings.")]


def test_a_case_for_a_code_has_that_code_as_its_value():
    """The Further Error Information of the Terminate Connection Request
    PDUs depends on the Fatal Error Status, and the rows give the status as
    "01h". A range of codes is not a single value."""

    spec = document_of(
        figure_of(
            1,
            "Foo Request Data Structure",
            ("Bytes", "Description"),
            ("01:00", "Foo Error Status (FES)"),
            (
                "05:02",
                holding(
                    "Foo Error Information (FEI):",
                    table_of(
                        ("FES", "Definition"),
                        ("00", "Reserved"),
                        ("01h", "Foo Offset: Where the error is."),
                        ("02h to FFFFh", "Reserved"),
                    ),
                ),
            ),
        )
    )
    cases = spec.structures[0].fields[1].cases

    assert [(c.selector, c.name, c.role) for c in cases] == [
        ("FES", "Reserved", "reserved"),
        ("FES", "Foo Offset", "field"),
        ("FES", "Reserved", "reserved"),
    ]
    assert [[(w.name, w.value) for w in c.when] for c in cases] == [
        [("00", 0)],
        [("01h", 1)],
        [("02h to FFFFh", None)],
    ]


SECTIONS = {
    "5.1": "Identify Controller Data Structure (CNS 01h)",
    "5.2": "Active Namespace ID list (CNS 02h)",
    "5.3": "Get Underlying Controller List (CNS 21h)",
    "5.4": "I/O Command Set specific Identify Controller (CNS 06h, CSI 04h)",
    "5.5": "Personality (Personality Identifier 3h)",
    "5.6": "Event of another table (Event Type 00h)",
}


def cns_values(rows):
    """A table of CNS values of 'rows', each a value, its reference and
    whether its row says Reserved, as the Identify command's"""

    from senfd.documents.spec import Entry, Source, Values

    return Values(
        kind="cns_values",
        name="Identify",
        columns=["cns_value", "description", "reference"],
        entries=[
            Entry(
                value=value,
                value_column="cns_value",
                columns={"reference": reference}
                | ({"event": "Reserved"} if reserved else {}),
            )
            for value, reference, reserved in rows
        ],
        source=Source(document="Base", figure_nr=336),
    )


def test_a_code_is_named_by_the_section_its_reference_cites():
    from senfd.documents.spec import name_by_sections

    document = SpecDocument()
    document.values.append(
        cns_values(
            [
                ("01h", "5.1", False),
                ("06h", "5.4", False),
                ("03h", "5.5", False),
                ("1Fh", "", False),
                ("00h", "5.6", True),
                ("0Bh to 0Fh", "5.1", False),
            ]
        )
    )
    name_by_sections(document, SECTIONS)
    assert [e.name for e in document.values[0].entries] == [
        "Identify Controller Data Structure",
        "I/O Command Set specific Identify Controller",
        "Personality",
        None,
        None,
        None,
    ]
    assert document.errata == []


def test_a_reference_to_the_section_of_another_code_is_a_candidate_erratum():
    """CNS 14h of Base 2.4 cites the section of CNS 21h, and CNS 02h cites "0";
    each takes the section whose title names it, where there is one"""

    from senfd.documents.spec import name_by_sections

    document = SpecDocument()
    document.values.append(
        cns_values([("14h", "5.3", False), ("02h", "0", False), ("01h", "5.1", False)])
    )
    name_by_sections(document, SECTIONS)
    assert [e.name for e in document.values[0].entries] == [
        None,
        "Active Namespace ID list",
        "Identify Controller Data Structure",
    ]
    (erratum,) = document.errata
    assert (erratum.code, erratum.found) == ("reference", "5.3")
    assert erratum.message.startswith(
        "14h: the reference 5.3 is the section of CNS 21h"
    )


def test_a_field_records_its_range_under_each_condition_heading_the_ranges():
    """As the PDU Header Digest of NVMe over TCP 1.3 Figure 30, which is bytes
    75:72 when HDGSTF=1 and not present when HDGSTF=0"""

    from senfd.tables import Cell

    spec = document_of(
        figure_of(
            1,
            "Foo PDU",
            ("Bytes", Cell(text="Bytes", merged="left"), "Description"),
            ("03:00", "03:00", "Foo Header (FH): The header."),
            ("HDGSTF=1", "HDGSTF=0", ""),
            ("07:04", "Not present", "PDU Header Digest (HDGST): The digest."),
        )
    )
    (structure,) = spec.structures
    digest = structure.fields[-1]
    assert (digest.acronym, digest.range, digest.upper, digest.lower) == (
        "HDGST",
        "07:04",
        7,
        4,
    )
    assert [p.model_dump() for p in digest.placements] == [
        {"condition": "HDGSTF=1", "range": "07:04", "upper": 7, "lower": 4},
        {"condition": "HDGSTF=0", "range": None, "upper": None, "lower": None},
    ]
    assert structure.fields[0].placements == []


def test_a_feature_has_the_dwords_of_the_section_its_identifier_names():
    """Base 2.4 describes CDW12 of Flexible Data Placement Events (1Eh) in a
    figure whose caption names Flexible Data Placement (1Dh), and Reservation
    Notification Mask (82h) in one whose caption names no feature; the
    section title gives the identifier of each"""

    from senfd.documents.spec import Dwords, Feature, Source, link_features

    def source(figure_nr, section_title):
        return Source(
            document="example",
            figure_nr=figure_nr,
            section="1.1",
            section_title=section_title,
        )

    document = SpecDocument()
    for identifier, name in ((0x1D, "Foo Placement"), (0x1E, "Foo Placement Events")):
        document.features[name] = Feature(
            identifier=identifier, name=name, source=source(1, "Feature Identifiers")
        )
    document.dwords = {
        "foo_placement": [
            Dwords(lower=11, upper=11, source=source(2, "Foo Placement")),
            Dwords(
                lower=12,
                upper=12,
                source=source(4, "Foo Placement Events (Feature Identifier 1Eh)"),
            ),
        ],
        "foo_mask": [
            Dwords(
                lower=11,
                upper=11,
                source=source(3, "Foo Placement Events (Feature Identifier 1Eh)"),
            )
        ],
    }
    # Of a key, a figure the section places and one nothing places
    document.dwords["bar"] = [
        Dwords(
            lower=13,
            upper=13,
            source=source(5, "Foo Placement Events (Feature Identifier 1Eh)"),
        ),
        Dwords(lower=14, upper=14, source=source(6, "Bar")),
    ]
    used: set = set()
    link_features(document, used)

    features = document.features
    assert [d.source.figure_nr for d in features["Foo Placement"].sqe] == [2]
    assert [d.source.figure_nr for d in features["Foo Placement Events"].sqe] == [
        3,
        4,
        5,
    ]
    assert {"foo_placement", "foo_mask"} <= used

    from senfd.documents.spec import unassigned_of

    unassigned = unassigned_of(document.dwords, used)
    assert {k: [d.source.figure_nr for d in v] for k, v in unassigned.items()} == {
        "bar": [6]
    }


def test_a_reference_to_the_section_of_another_kind_of_code_names_the_value():
    """Only a section titled by the table's own label, as "(CNS 21h)" for
    the CNS values, names another value; a section titled by another label,
    as "(Personality Identifier 3h)", is the section the value cites. A code
    that two titles name, as CNS 07h of two command sets, takes neither."""

    from senfd.documents.spec import name_by_sections

    sections = SECTIONS | {
        "5.7": "Foo of the NVM Command Set (CNS 07h, CSI 00h)",
        "5.8": "Foo of the ZNS Command Set (CNS 07h, CSI 02h)",
    }
    document = SpecDocument()
    document.values.append(
        cns_values([("01h", "5.1", False), ("05h", "5.5", False), ("07h", "0", False)])
    )
    name_by_sections(document, sections)
    assert [e.name for e in document.values[0].entries] == [
        "Identify Controller Data Structure",
        "Personality",
        None,
    ]
    assert document.errata == []


def test_a_byte_diagram_marking_the_msb_in_the_highest_byte_is_little_endian():
    from senfd.documents.spec import byte_order_of

    assert byte_order_of({"msb_byte": "3", "lsb_byte": "0"}) == "little-endian"
    assert byte_order_of({"msb_byte": "0", "lsb_byte": "3"}) == "big-endian"
    assert byte_order_of({"msb_byte": "2", "lsb_byte": "2"}) is None
    assert byte_order_of({}) is None


def test_completion_dwords_go_to_the_feature_their_section_names():
    from senfd.documents.spec import Dwords, Feature, Source, link_features

    def source(figure_nr, section_title):
        return Source(
            document="example",
            figure_nr=figure_nr,
            section="1.1",
            section_title=section_title,
        )

    document = SpecDocument()
    document.features["Foo"] = Feature(
        identifier=0x82, name="Foo", source=source(1, "Feature Identifiers")
    )
    document.dwords = {
        "cqe:bar_configuration": [
            Dwords(lower=0, upper=0, source=source(2, "Foo (Feature Identifier 82h)"))
        ]
    }
    used: set = set()
    link_features(document, used)
    assert [d.source.figure_nr for d in document.features["Foo"].cqe] == [2]
    assert document.features["Foo"].sqe == []
    assert "cqe:bar_configuration" in used


def test_a_figure_of_a_feature_section_goes_to_the_feature_not_the_command():
    """Base 2.4 gives Command Dword 11 of Host Metadata, Features 7Dh, 7Eh
    and 7Fh, in a figure captioned "Set Features - Command Dword 11"; the
    figure is the features', and Set Features keeps its own figures"""

    from senfd.documents.spec import (
        Command,
        CommandSet,
        Dwords,
        Entry,
        Source,
        Values,
        alias,
        resolve,
    )

    def source(figure_nr, section_title):
        return Source(
            document="example",
            figure_nr=figure_nr,
            section="1.1",
            section_title=section_title,
        )

    document = SpecDocument()
    document.command_sets = {
        "admin": CommandSet(
            name="Admin",
            commands={
                "set_features": Command(
                    name="Set Features", opcode=9, source=source(1, "Opcodes")
                )
            },
        )
    }
    metadata = "Host Metadata (Feature Identifier 7Dh), (Feature Identifier 7Eh), "
    document.dwords = {
        "set_features": [
            Dwords(lower=10, upper=10, source=source(2, "Set Features command")),
            Dwords(
                lower=11,
                upper=11,
                source=source(3, metadata + "(Feature Identifier 7Fh)"),
            ),
        ]
    }
    names = {"7Dh": "Foo Metadata", "7Eh": "Bar Metadata", "7Fh": "Baz Metadata"}
    document.values = [
        Values(
            kind="feature_identifiers",
            name="Feature Identifiers",
            columns=["identifier", "feature_name"],
            source=source(4, "Feature Identifiers"),
            entries=[Entry(value=v, name=n) for v, n in names.items()],
        )
    ]
    resolve(document)

    command = document.command_sets["admin"].commands["set_features"]
    assert [d.source.figure_nr for d in command.sqe] == [2]
    for name in names.values():
        feature = document.features[alias(name)]
        assert [d.source.figure_nr for d in feature.sqe] == [3]
    assert document.unassigned == {}


def test_the_section_of_a_feature_names_it_and_another_name_is_an_erratum():
    """Base 2.4 Figure 32 names feature 06h "Volatile Write Cached", and the
    section that defines it, "Volatile Write Cache (Feature Identifier 06h)",
    and the tables after it name it "Volatile Write Cache" """

    from senfd.documents.spec import Dwords, Entry, Source, Values, resolve

    def source(figure_nr, section_title):
        return Source(
            document="example",
            figure_nr=figure_nr,
            section="1.1",
            section_title=section_title,
        )

    document = SpecDocument()
    document.dwords = {
        "foo_cache": [
            Dwords(
                lower=11,
                upper=11,
                source=source(3, "Foo Cache (Feature Identifier 06h)"),
            )
        ]
    }
    document.values = [
        Values(
            kind="feature_identifiers",
            name="Feature Requirements",
            columns=["identifier", "feature_name"],
            source=source(1, "Feature Requirements"),
            entries=[Entry(value="06h", name="Foo Cached")],
        ),
        Values(
            kind="feature_identifiers",
            name="Feature Identifiers",
            columns=["identifier", "feature_name"],
            source=source(2, "Feature Identifiers"),
            entries=[Entry(value="06h", name="Foo Cache")],
        ),
    ]
    resolve(document)

    assert list(document.features) == ["foo_cache"]
    feature = document.features["foo_cache"]
    assert (feature.name, [d.source.figure_nr for d in feature.sqe]) == (
        "Foo Cache",
        [3],
    )
    (erratum,) = [e for e in document.errata if e.code == "name"]
    assert (erratum.found, erratum.source.figure_nr) == ("Foo Cached", 1)


def test_a_footnote_marker_after_the_last_sentence_is_a_footnote():
    """Base 2.4 marks footnote 7 on CNS descriptions, as "... processing the
    command.7", and footnote 1 on fields of Format NVM, as "... specific
    definition.1"; the marker is no part of the text"""

    from senfd.documents.spec import entry_of, footnoted

    assert footnoted("Its definition.1") == ("Its definition.", [1])
    assert footnoted("Of the field.2, 3") == ("Of the field.", [2, 3])
    assert footnoted("Revision 2.1") == ("Revision 2.1", [])
    assert footnoted("Set to 1.") == ("Set to 1.", [])
    entry = entry_of({"value": "05h", "description": "Foo for the command.7"})
    assert (entry.description, entry.footnotes) == ("Foo for the command.", [7])


def test_a_field_has_the_footnotes_marked_at_the_end_of_its_description():
    spec = document_of(
        figure_of(
            1,
            "Foo Structure",
            ("Bytes", "Description"),
            ("03:00", "Foo Header (FH): The header, of a specific definition.1"),
        )
    )
    (structure,) = spec.structures
    (field,) = structure.fields
    assert (field.description, field.footnotes) == (
        "The header, of a specific definition.",
        [1],
    )


def test_a_marker_read_as_superscript_is_a_footnote_of_the_name_value_or_column():
    """
    The readers return a footnote marker as superscript digits, for example on "List
    Exported Controllers1" of Base 2.4 Figure 375, "000b1" of Figure 542 and "Number of
    Placement Handles 2" of NVM 1.3 Figure 134. The marker is not part of the text.
    Digits of the text and an exponent are kept.
    """

    from senfd.documents.spec import entry_of, typed_of

    entry = entry_of(
        {
            "value": "03h",
            "management_operation": "List Exported Controllers\u00b9",
            "scope": "NVM subsystem\u00b9 / Namespace\u00b2",
        }
    )
    assert entry.columns == {
        "management_operation": "List Exported Controllers",
        "scope": "NVM subsystem / Namespace",
    }
    assert entry.footnotes == [1, 2]
    entry = entry_of({"value": "000b\u00b9", "description": "Not supported\u00b2"})
    assert (entry.value, entry.description, entry.footnotes) == (
        "000b",
        "Not supported",
        [1, 2],
    )
    entry = entry_of({"value": "1h", "name": "TSEN1", "description": "2\u00b9\u2076"})
    assert (entry.name, entry.description, entry.footnotes) == (
        "TSEN1",
        "2\u00b9\u2076",
        [],
    )
    typed = typed_of("000b\u00b9")
    assert typed is not None and (typed.lower, typed.footnotes) == (0, [1])

    spec = document_of(
        figure_of(
            1,
            "Foo Structure",
            ("Bytes", "Description"),
            ("01:00", "Number of Foos \u00b2 (NFOO): The number."),
            ("03:02", "Foo 0 Associated RUH\u00b2: The handle."),
        )
    )
    (structure,) = spec.structures
    assert [(f.name, f.acronym, f.footnotes) for f in structure.fields] == [
        ("Number of Foos", "NFOO", [2]),
        ("Foo 0 Associated RUH", None, [2]),
    ]


def test_a_marker_on_a_lone_0_or_1_or_within_a_value_is_a_footnote():
    """
    NVM 1.3 Figure 165 marks the bit size "0" as "0¹". Base 2.4 Figure 769 marks
    commands inside the one cell that lists them, twice with the same footnotes. "10³"
    of MI 2.2 Figure 14 is an exponent.
    """

    from senfd.documents.spec import entry_of

    entry = entry_of({"value": "0h", "foo_bit_size": "0\u00b9"})
    assert (entry.columns, entry.footnotes) == ({"foo_bit_size": "0"}, [1])
    entry = entry_of(
        {
            "command": "Foo (Admin)\u2074 Bar (source)\u00b2 Baz (source)\u00b2",
            "description": "Allowed",
        },
        "command",
    )
    assert (entry.value, entry.marked) == (
        "Foo (Admin) Bar (source) Baz (source)",
        {"command": [4, 2]},
    )
    entry = entry_of({"value": "kilo / k 10\u00b3"})
    assert (entry.value, entry.footnotes) == ("kilo / k 10\u00b3", [])


def test_an_entry_naming_a_value_of_another_field_links_to_it():
    """Reporting Options 1h of Zone Management Receive, "List the zones in the
    ZSE:Empty state.", names value 1h of the field ZS of the Zone Descriptor,
    ZNS 1.5 Figure 38; a field that has only some of the names named, and an
    entry with a name of its own, are not linked"""

    from senfd.documents.spec import (
        Bits,
        Entry,
        Source,
        Structure,
        Values,
        link_named_values,
    )

    def field(acronym, names):
        return Bits(
            name=acronym,
            acronym=acronym,
            unit="bits",
            role="field",
            kind="span",
            range="7:4",
            upper=7,
            lower=4,
            width=4,
            values=[Entry(value=v, name=n) for v, n in names],
        )

    document = SpecDocument()
    document.structures = [
        Structure(
            name="Zone Descriptor",
            kind="data_structure",
            unit="bytes",
            fields=[field("ZS", [("1h", "Empty"), ("Eh", "Full")])],
            source=Source(document="ZNS", figure_nr=38),
        ),
        Structure(
            name="Other",
            kind="data_structure",
            unit="bytes",
            fields=[field("OS", [("0h", "Empty")])],
            source=Source(document="ZNS", figure_nr=40),
        ),
    ]
    document.values = [
        Values(
            kind="other",
            columns=["value", "description"],
            entries=[
                Entry(value="1h", description="List the zones in the ZSE:Empty state."),
                Entry(value="5h", description="List the zones in the ZSF:Full state."),
                Entry(value="8h", name="Named", description="Of the ZSE:Empty state."),
            ],
            source=Source(document="ZNS", figure_nr=35),
        )
    ]
    link_named_values(document)

    links = [e.refers_to for e in document.values[0].entries]
    assert [(r.source.figure_nr, r.field, r.value, r.acronym) for r in links[:2]] == [
        (38, "ZS", "1h", "ZSE"),
        (38, "ZS", "Eh", "ZSF"),
    ]
    assert links[2] is None


def test_a_code_is_named_by_the_section_of_the_document_its_reference_names():
    """
    CNS 00h and 09h of Base 2.4 cite "NVM Express NVM Command Set Specification", whose
    sections titled "(CNS 00h)" and "(CNS 09h, CSI 00h)" describe them. ZNS 1.5 cites
    that document without "NVM Express". CNS 0Ah cites "I/O Command Set Specification",
    and two of the three command sets give its section the same title. No name is given
    to a code that one of two titles names, to a code of a document without its section,
    or to a code of no document. Nor is 09h named, because its title, except for the
    code, already names 00h.
    """

    from senfd.documents.spec import name_by_documents

    nvm = "NVM Express Foo Command Set Specification, Revision 1-3 Ratified 2026-07-31"
    zns = "NVM Express Zoned Foo Command Set Specification, Revision 1-5"
    kv = "NVM Express Key Foo Command Set Specification, Revision 1-4"
    merged = SpecDocument()
    merged.values = [
        cns_values(
            [
                ("01h", "5.1", False),
                ("00h", "NVM Express Foo Command Set Specification", False),
                # As ZNS 1.5 cites the NVM Command Set, without "NVM Express"
                ("09h", "Foo Command Set Specification", False),
                ("0Ah", "I/O Command Set Specification", False),
                ("0Bh", "NVM Express Foo Command Set Specification", False),
                ("0Ch", "I/O Command Set Specification", False),
                ("0Dh", "NVM Express Bar Specification", False),
            ]
        )
    ]
    merged.values[0].entries[0].name = "Identify Controller Data Structure"
    merged.sections = {
        "Base": {"5.1": SECTIONS["5.1"]},
        nvm: {
            "4.1": "Foo Identify Namespace Data Structure (CNS 00h)",
            "4.2": "Foo Identify Namespace Data Structure (CNS 09h, CSI 00h)",
            "4.3": "Foo Specific Namespace (CNS 0Ah, CSI 00h)",
            "4.4": "Foo Feature (Feature Identifier 0Bh)",
        },
        zns: {
            "4.3": "Foo specific Namespace (CNS 0Ah, CSI 02h)",
            "4.4": "Bar Namespace (CNS 0Ch, CSI 02h)",
        },
        kv: {
            "4.3": "Specific Foo Namespace (CNS 0Ah, CSI 01h)",
            "4.4": "Specific Foo Namespace (CNS 0Ch, CSI 01h)",
        },
    }
    name_by_documents(merged)
    assert [e.name for e in merged.values[0].entries] == [
        "Identify Controller Data Structure",
        "Foo Identify Namespace Data Structure",
        None,
        "Foo Specific Namespace",
        None,
        None,
        None,
    ]


def test_the_section_titles_of_each_document_are_kept_in_its_merge(tmp_path):
    """A merge names a code by a section of another document, so the spec
    document of each document keeps its section titles, and the merge those
    of every document"""

    spec = spec_of(Path("example") / "example.docx", tmp_path)
    assert spec.sections["example"]["1.2"] == "Ding command"
    assert merge([spec]).sections == spec.sections


def test_a_reference_to_a_number_two_sections_share_names_by_the_one_for_the_code():
    """The Base 2.4 PDF numbers the sections of CNS 14h and CNS 21h both
    5.2.14.3.1, and both codes cite it: each takes the section whose title
    names it, and neither is a candidate erratum"""

    from senfd.documents.spec import name_by_sections

    sections = SECTIONS | {
        "5.3": "Primary Controller Capabilities (CNS 14h)",
        "5.3 (2)": "Get Underlying Controller List (CNS 21h)",
    }
    document = SpecDocument()
    document.values.append(
        cns_values(
            [
                ("14h", "5.3", False),
                ("21h", "5.3", False),
                ("01h", "5.1", False),
                ("22h to 2Fh", "5.3", False),
            ]
        )
    )
    name_by_sections(document, sections)
    assert [e.name for e in document.values[0].entries] == [
        "Primary Controller Capabilities",
        "Get Underlying Controller List",
        "Identify Controller Data Structure",
        None,
    ]
    assert document.errata == []


def test_a_long_name_in_a_list_of_names_is_a_name():
    """Base 2.4 Figure 104 gives the status codes by name alone; a name of
    more than four words, as "Invalid Number of Controller Resources", reads
    as no name by itself, but the list it is in is of names. A range, and a
    list whose entries have descriptions, are left as they are."""

    from senfd.documents.spec import Entry, Source, Values, name_lists_of_names

    def values(*rows):
        return Values(
            kind="status_values",
            columns=["value", "description"],
            entries=[
                Entry(value=value, value_column="value", name=name, description=text)
                for value, name, text in rows
            ],
            source=Source(document="Base", figure_nr=104),
        )

    names = values(
        ("20h", "Invalid Secondary Controller State", ""),
        ("21h", None, "Invalid Number of Controller Resources"),
        ("22h", "Invalid Controller Identifier", ""),
        ("23h", None, "Sanitize Prohibited While Persistent Memory Region is Enabled"),
        ("80h to BFh", None, "I/O Command Set Specific or Fabrics Command Specific"),
    )
    described = values(
        ("01h", "Invalid Field", "A reserved field is set."),
        ("02h", None, "Invalid Number of Controller Resources"),
    )
    sentences = values(
        ("01h", "Foo", ""),
        ("02h", None, "The value is not supported by the controller."),
        ("03h", None, "Ignored by the Controller in Any State"),
    )
    document = SpecDocument(values=[names, described, sentences])
    name_lists_of_names(document)
    assert [e.name for e in names.entries] == [
        "Invalid Secondary Controller State",
        "Invalid Number of Controller Resources",
        "Invalid Controller Identifier",
        "Sanitize Prohibited While Persistent Memory Region is Enabled",
        None,
    ]
    assert names.entries[1].description == ""
    assert [e.name for e in described.entries] == ["Invalid Field", None]
    assert [e.name for e in sentences.entries] == ["Foo", None, None]


def test_an_entry_citing_a_figure_is_not_laid_out_by_a_structure_it_names():
    """CQED0 and CQED1 of Base 2.4 Figure 435 cite Figures 151 and 152, dwords of a
    command, and name "Completion Queue Entry Dword 0", the caption of Figure 497"""

    spec = document_of(
        figure_of(
            1,
            "Pending Foo Data Structure",
            ("Bytes", "Description"),
            (
                "03:00",
                "Foo Queue Entry Dword 0 (FQED0): The contents of the Foo Queue "
                "Entry Dword 0 as defined in Figure 3.",
            ),
            (
                "07:04",
                "Foo Queue Entry Dword 1 (FQED1): The contents of the Foo Queue "
                "Entry Dword 1 as defined in Figure 4.",
            ),
        ),
        figure_of(
            2,
            "Foo Queue Entry Dword 0",
            ("Bits", "Description"),
            ("31:01", "Reserved"),
            ("00", "Foo Spin (FS): The spin."),
        ),
    )
    entries = spec.structures[0].fields
    assert [f.array is not None for f in entries] == [True, True]
    assert [f.structure for f in entries] == [None, None]


def test_an_array_whose_last_entry_names_a_field_is_counted_by_that_field():
    """The last entry of ZNS 1.5 Figure 47 is "Zone Identifier NZID-1", and NZID is a
    field of the figure; "Namespace Identifier N" of Base 2.4 Figure 140 names none"""

    spec = document_of(
        figure_of(
            47,
            "Foo Zone List",
            ("Bytes", "Description"),
            ("01:00", "Number of Zone Identifiers (NZID): The number."),
            ("07:02", "Reserved"),
            ("15:08", "Zone Identifier 0: The first."),
            ("23:16", "Zone Identifier 1: The second."),
            ("...", ""),
            ("8*NZID + 7:8*NZID", "Zone Identifier NZID-1: The last."),
        ),
        figure_of(
            140,
            "Foo Namespace List",
            ("Bytes", "Description"),
            ("03:00", "Namespace Identifier 0: The first."),
            ("07:04", "Namespace Identifier 1: The second."),
            ("...", ""),
            ("4*N + 3:4*N", "Namespace Identifier N: The last."),
        ),
    )
    zones, namespaces = spec.structures
    assert {f.array.counted_by for f in zones.fields if f.array} == {"NZID"}
    assert {f.array.counted_by for f in namespaces.fields if f.array} == {None}


def test_an_array_is_counted_by_the_field_that_gives_its_letter_or_its_number():
    """NUMHENT of Base 2.4 Figure 400 is "represented as M", the letter of "Host
    Entry M"; Figure 532 says "where N is the value of the NMED field"; REGSTRNT of
    Figure 671 "indicates the number of Registrant data structures" """

    def listed(number, caption, counting, last, last_description="The last."):
        return figure_of(
            number,
            caption,
            ("Bytes", "Description"),
            ("01:00", counting),
            ("07:02", "Reserved"),
            ("15:08", "Foo Entry 0: The first."),
            ("23:16", "Foo Entry 1: The second."),
            ("...", ""),
            ("8*N + 15:8*N + 8", f"Foo Entry {last}: {last_description}"),
        )

    spec = document_of(
        listed(1, "Foo A List", "Number of Foo (NFA): It is represented as M.", "M"),
        listed(
            2,
            "Foo B List",
            "Number of Foo (NFB): How many.",
            "N",
            "The last, where N is the value of the NFB field.",
        ),
        listed(3, "Foo C List", "Foo Count (NFC): The number of Foo Entries.", "n"),
        listed(4, "Foo D List", "Foo Count (NFD): How many.", "N"),
    )
    assert [
        {f.array.counted_by for f in s.fields if f.array} for s in spec.structures
    ] == [{"NFA"}, {"NFB"}, {"NFC"}, {None}]


def test_an_array_is_counted_by_the_field_of_its_letter_in_the_other_case():
    """SLM 1.3 Figure 26 names the last entry "Addressable Namespace n", and N is the
    acronym of the field "Number of Entries" """

    spec = document_of(
        figure_of(
            26,
            "Foo Log Page",
            ("Bytes", "Description"),
            ("1:0", "Number of Entries (N): How many are in this data structure."),
            ("15:2", "Reserved"),
            ("31:16", "Foo Entry 1: The first."),
            ("47:32", "Foo Entry 2: The second."),
            ("...", ""),
            ("N*16-1:(N-1)*16", "Foo Entry n: The last."),
        ),
    )
    arrays = [f.array for f in spec.structures[0].fields if f.array]
    assert {(a.counted_by, a.counted_from_zero) for a in arrays} == {("N", False)}


def sized(caption, *fields):
    """The keys for the size of a structure of 'fields', which ends in bytes whose
    number the data gives"""

    rows = [(f"{n}", text) for n, text in enumerate(fields)]
    tail = (f"N:{len(fields)}", "Foo Bytes (FB): The bytes.")
    figure = figure_of(26, caption, ("Bytes", "Description"), *rows, tail)
    structure = document_of(figure).structures[0]
    assert structure.size is None
    return (
        structure.sized_by,
        structure.size_unit,
        structure.size_added,
        structure.size_at_zero,
    )


NOT_SIZED: tuple = ([], None, 0, None)


@pytest.mark.parametrize(
    "caption, text, unit",
    [
        ("Foo Descriptor", "The size in bytes of this Foo Descriptor", "bytes"),
        ("Foo Descriptors", "Number of bytes in the Foo Descriptor", "bytes"),
        ("Foo Log Page", "The length, in dwords, of this log page", "dwords"),
        ("Foo Log Page - Enhanced", "The size of this log page in bytes", "bytes"),
        ("Foo Log Page", "The length in bytes of the entire Foo log page", "bytes"),
        ("Foo PDU", "Total length of PDU (including CH and DATA) in bytes", "bytes"),
    ],
)
def test_a_structure_is_sized_by_the_field_that_holds_its_whole_size(
    caption, text, unit
):
    """DSZE of Base 2.4 Figure 294, LEN of the element descriptors of MI 2.2, LPL of the
    Rate Limiting Log Page of NVM 1.3, SZE of Base 2.4 Figure 277, TDLPL of the Discovery
    log page, and PLEN of the PDUs of TCP 1.3"""

    assert sized(caption, f"Foo Size (FSZ): {text}.") == (["FSZ"], unit, 0, None)


def test_a_pdu_is_sized_by_its_pdu_length_that_gives_only_the_unit():
    """PLEN of the Kickstart Discovery Request PDU of TCP 1.3"""

    text = "PDU Length (PLEN): Variable length in bytes."
    assert sized("Foo PDU", text) == (["PLEN"], "bytes", 0, None)


@pytest.mark.parametrize(
    "text",
    [
        "The length in bytes of this header",
        "The size in bytes of the Foo Bytes field",
        "The size in bytes of each Foo Descriptor Entry",
        "Info about the length of the Foo Descriptor",
        "The length in bytes of the header that follows. The total length of the foo "
        "header in bytes is the value in this field plus 3",
    ],
)
def test_a_structure_is_not_sized_by_the_field_that_holds_another_size(text):
    """DPLPHL, VSS and CFIDS of Base 2.4, AEOLLI of MI 2.2, and EHL of Base 2.4 Figure
    234"""

    assert sized("Foo Descriptor", f"Foo Size (FSZ): {text}.") == NOT_SIZED


def test_a_structure_with_two_fields_for_its_whole_size_is_sized_by_neither():
    text = "The size in bytes of this Foo Descriptor."
    fields = (f"Foo Size (FSZ): {text}", f"Bar Size (BSZ): {text}")
    assert sized("Foo Descriptor", *fields) == NOT_SIZED


@pytest.mark.parametrize(
    "name, text, expected",
    [
        (
            "Foo Descriptor",
            "The length of the Foo Descriptor in bytes.",
            (["LEN"], "bytes", 0, None),
        ),
        (
            "Foo Descriptor",
            "The total length of the Foo Descriptor in bytes is the value in this field "
            "plus 2. This field shall be cleared to 0h.",
            (["LEN"], "bytes", 2, None),
        ),
        (
            "Foo List",
            "The length of the Foo List in bytes. If the Foo Overflow bit is set to '1', "
            "then this field shall be cleared to 0h.",
            (["LEN"], "bytes", 0, "unknown"),
        ),
        ("Foo PDU", "Total length of PDU in bytes.", (["LEN"], "bytes", 0, None)),
        ("PDU Foo Header", "Total length of PDU in bytes.", ([], None, 0, None)),
        ("Foo Descriptor", "The length of the bar in bytes.", ([], None, 0, None)),
    ],
)
def test_a_structure_whose_fields_have_a_fixed_size_can_be_sized_by_a_field(
    name, text, expected
):
    """LEN of MI 2.2 Figure 187, whose fields are 4 bytes; MUDL of Base 2.4 Figure 269,
    which "shall be cleared to 0h"; AEOLTL of MI 2.2 Figure 61, which is cleared to 0h
    where the list overflows; and PLEN of the PDU Common Header of TCP 1.3 Figure
    25, which is the length of the PDU and not of the header"""

    spec = document_of(
        figure_of(
            26,
            name,
            ("Bytes", "Description"),
            ("0", f"Length (LEN): {text}"),
            ("1", "Foo Type (FT): The type."),
        )
    )
    found = spec.structures[0]
    assert found.size == 2
    got = (found.sized_by, found.size_unit, found.size_added, found.size_at_zero)
    assert got == expected


def test_a_number_that_a_description_adds_to_a_size_is_recorded():
    """NIDL of Base 2.4 Figure 342, where 0 also ends the list, and RLEN of the Topology
    MultiRecord of MI 2.2"""

    text = (
        "Foo Length (FL): The length in bytes of the Foo Bytes field. The total length "
        "of the Foo Descriptor in bytes is the value in this field plus four. If this "
        "field is cleared to 0h, then the end of the Foo Descriptor list."
    )
    assert sized("Foo Descriptor", text) == (["FL"], "bytes", 4, "end_of_list")
    text = (
        "Foo Length (FL): The length of the MultiRecord Area in bytes without including "
        "the first 5 bytes that are common to all MultiRecords."
    )
    assert sized("Foo MultiRecord", text) == (["FL"], "bytes", 5, None)


def test_a_size_that_is_the_sum_of_two_fields_names_both():
    """EHL and EL of the Persistent Event Format, Base 2.4 Figure 234"""

    header = (
        "Event Header Length (EHL): The length in bytes of the header that follows. The "
        "total length of the event header in bytes is the value in this field plus 3."
    )
    event = (
        "Event Length (EL): The length in bytes of the data that follows. The total "
        "length of the event in bytes is the value in this field plus the value in the "
        "Event Header Length field plus 3."
    )
    assert sized("Foo Event Format", header, event) == (["EHL", "EL"], "bytes", 3, None)
    assert sized("Foo Event Format", event) == NOT_SIZED


def test_the_value_0_of_a_size_that_is_not_reported_is_unknown():
    """TDLPL of the Discovery log page of Base 2.4"""

    text = (
        "Foo Size (FSZ): The length in bytes of the entire Foo log page. If the value in "
        "this field is cleared to 0h, then this field is not reported."
    )
    assert sized("Foo Log Page", text) == (["FSZ"], "bytes", 0, "unknown")


def test_a_structure_sized_by_a_subfield_gives_the_path_to_it():
    """AEOLTL within AEOLLI of the AE Occurrence List of MI 2.2"""

    from senfd.documents.spec import Bits, Source, Structure, give_size_fields

    common = {"unit": "bits", "role": "field", "kind": "span"}
    inner = Bits(
        name="Foo List Total Length",
        acronym="FLTL",
        range="22:0",
        upper=22,
        lower=0,
        width=23,
        description="The length in bytes of the Foo List data structure.",
        **common,
    )
    outer = Bits(
        name="Foo List Length Info",
        acronym="FLLI",
        range="23:0",
        upper=23,
        lower=0,
        width=24,
        description="Info about the length of the Foo List data structure.",
        fields=[inner],
        **common,
    )
    structure = Structure(
        name="Foo List",
        kind="data_structure",
        unit="bytes",
        fields=[outer],
        source=Source(document="example", figure_nr=61),
    )
    give_size_fields(structure)
    assert structure.sized_by == ["FLLI.FLTL"]


@pytest.mark.parametrize(
    "counting, last",
    [
        (
            "The number of downstream channels.",
            "The last. N is equal to the value in the NUMF field minus 1h.",
        ),
        ("The count.", "The last. N is the equal to the value of the NUMF field."),
        (
            "The count.",
            "The last. N is defined as the value in the NUMF field minus 1.",
        ),
        ("The number\nof Foo Entries in this list.", "The last."),
        ("The number of foos contained in the log page.", "The last."),
        ("The number of records contained in this log page.", "The last."),
    ],
)
def test_an_array_is_counted_by_the_field_that_the_text_relates_to_it(counting, last):
    """TWMCDC of MI 2.2 Figure 189, ECPDC of Figure 186, NUMKR of TCP 1.3 Figure 35,
    NUMAEE of MI 2.2 Figure 91, NUMPSUB of Base 2.4 Figure 282, NUMREC of Figure 322"""

    spec = document_of(
        figure_of(
            26,
            "Foo Log Page",
            ("Bytes", "Description"),
            ("1:0", f"Foo Number (NUMF): {counting}"),
            ("3:2", "Foo Revision (FR): The number of the revision."),
            ("7:4", "Foo Entry 0: The first."),
            ("...", ""),
            ("(N*4)+7:(N*4)+4", f"Foo Entry N: {last}"),
        ),
    )
    arrays = [f.array for f in spec.structures[0].fields if f.array]
    assert [a.counted_by for a in arrays] == ["NUMF", "NUMF"]


@pytest.mark.parametrize(
    "ranged, text, expected",
    [
        ("(FL - 1) + 4:04", "The bytes.", (["FL"], "bytes", 4, None)),
        ("((FL+GL)*4)+7:(FL*4)+8", "The bytes.", (["FL", "GL"], "dwords", 8, None)),
        (
            "N:M",
            "M is equal to the value of the FL field. N is equal to the value of the FL "
            "field plus the value of the GL field minus 1h.",
            (["FL", "GL"], "bytes", 0, None),
        ),
        ("N:M", "The bytes.", ([], None, 0, None)),
        ("(XL - 1) + 4:04", "XL is of another figure.", ([], None, 0, None)),
        ("15+2*FL+GL:16+2*FL", "The bytes.", ([], None, 0, None)),
        ("FL-GL-1:04", "The bytes.", ([], None, 0, None)),
        ("(GL+FL+4):(FL+4)", "GL+1 bytes.", ([], None, 0, None)),
        ("FL+4:04", "FL+1 bytes.", ([], None, 0, None)),
        ("(GL+FL+3):(FL+4)", "GL bytes.", (["FL", "GL"], "bytes", 4, None)),
        ("(ZL + 1) + 3:04", "ZL is 0's based.", ([], None, 0, None)),
    ],
)
def test_a_structure_is_sized_by_the_fields_that_its_last_byte_is_a_sum_of(
    ranged, text, expected
):
    """EXATLEN of Base 2.4 Figure 600, VSS and NVMECSS of Figure 431, the AE Occurrence
    of MI 2.2 Figure 62, HL of Base 2.4 Figure 875, which counts twice, and HMACV of
    Figure 689, whose range is a byte longer than HMACS says"""

    spec = document_of(
        figure_of(
            26,
            "Foo Attribute",
            ("Bytes", "Description"),
            ("0", "Foo Length (FL): The length of the Foo Bytes field."),
            ("1", "Goo Length (GL): The length of the Goo Bytes field."),
            ("2", "Zoo Length (ZL): The length. This is a 0's based value."),
            ("3", "Foo Type (FT): The type."),
            (ranged, f"Foo Bytes (FB): {text}"),
        )
    )
    found = spec.structures[0]
    assert found.size is None
    got = (found.sized_by, found.size_unit, found.size_added, found.size_at_zero)
    assert got == expected


def cases_of(spec, number):
    """The 'structure_cases' of the entries of the arrays of the figure 'number', by the
    figures, the selector, the figure that has it, and the value"""

    (found,) = [s for s in spec.structures if s.source.figure_nr == number]
    return [
        [
            (
                case.structure.figure_nr,
                case.selector,
                case.selector_in and case.selector_in.figure_nr,
                case.value,
            )
            for case in field.structure_cases
        ]
        for field in found.fields
        if field.array
    ]


FOO_PORTS = (
    ("Foo Connector Descriptor", ("Bytes", "Description"))
    + (("00", "Foo Port Descriptor Count (FPDC): The number of Foo Port Descriptors."),)
    + (("Impl Spec", "Foo Port Descriptor 0: The first Foo Port Descriptor."),)
    + (("Impl Spec", "Foo Port Descriptor N: The last Foo Port Descriptor."),)
)


def foo_port(number, caption, says):
    return figure_of(
        number,
        caption,
        ("Bytes", "Description"),
        ("00", f"Type (TYP): The type. {says}"),
        ("01", "Length (LEN): The length."),
    )


@pytest.mark.parametrize(
    "second, selected",
    [
        ("This field shall be set to 1h.", [("TYP", 184, 0), ("TYP", 185, 1)]),
        ("This field shall be cleared to 0h.", [(None, None, None)] * 2),
        ("It has some value.", [(None, None, None)] * 2),
    ],
)
def test_an_entry_that_one_of_two_structures_lays_out_has_both_as_cases(
    second, selected
):
    """An Upstream Port Descriptor of MI 2.2 Figure 182 is laid out by Figure 184 where
    TYP is 0, and by Figure 185 where TYP is 1"""

    from senfd.documents.spec import cite
    from senfd.query import array_and_structure

    spec = document_of(
        figure_of(182, *FOO_PORTS),
        foo_port(184, "Wire Foo Port Descriptor", "This field shall be cleared to 0h."),
        foo_port(185, "Bus Foo Port Descriptor", second),
    )
    expected = [(nr, *by) for nr, by in zip((184, 185), selected)]
    assert cases_of(spec, 182) == [expected, expected]
    figures = {s.source.figure_nr: s for s in spec.structures}
    assert [f.structure for f in figures[182].fields] == [None, None, None]
    assert {figures[nr].kind for nr in (184, 185)} == {"data_structure"}
    _, *told = array_and_structure(figures[182].fields[1])
    assert told == [
        f"can be laid out in [{cite(figures[nr].source)}]"
        + (f" where {selector} is {value}" if selector else "")
        for nr, selector, _, value in expected
    ]


def test_an_entry_that_one_structure_is_named_for_links_that_structure():
    """An Expansion Connector Port Descriptor of MI 2.2 Figure 186 is laid out by
    Figure 187, "Expansion Connector PCIe Port Descriptor\" """

    spec = document_of(
        figure_of(186, *FOO_PORTS),
        foo_port(187, "Foo Bus Port Descriptor", "This field shall be cleared to 0h."),
        foo_port(188, "Foo Port Descriptor Header", "The type."),
    )
    (found,) = [s for s in spec.structures if s.source.figure_nr == 186]
    linked = [f.structure and f.structure.figure_nr for f in found.fields]
    assert linked == [None, 187, 187]
    assert cases_of(spec, 186) == [[], []]


@pytest.mark.parametrize(
    "first, selected",
    [
        (
            "The first entry as defined in Figure 599 for long foo entries and as "
            "defined in Figure 320 for short foo entries, where TEL is a size.",
            [(599, "FMT", None, 2), (320, "FMT", None, 1)],
        ),
        (
            "Either the first Short Foo as defined in Figure 320 or the first Long Foo "
            "as defined in Figure 599.",
            [(320, None, None, None), (599, None, None, None)],
        ),
        ("The first entry as defined in Figure 599. Refer to Figure 320.", []),
    ],
)
def test_an_entry_that_two_figures_define_has_both_as_cases(first, selected):
    """ENTFMT of Base 2.4 Figure 598 selects between Figures 599 and 320. No field is
    known to select between Figures 320 and 321 for an entry of Figure 322."""

    from senfd.documents.spec import Entry, resolve

    def entry(number, caption):
        return figure_of(
            number,
            caption,
            ("Bytes", "Description"),
            ("07:00", "Foo Address (FADDR): The address."),
        )

    spec = document_of(
        figure_of(
            598,
            "Foo Management - Data",
            ("Bytes", "Description"),
            ("07:00", "Total Length (TDL): The length."),
            ("08", "Entry Format (FMT): The format of the entries."),
            ("(TEL - 1) + 9: 9", f"Foo Information Entry 0: {first}"),
            ("TDL - 1: TDL - TEL", "Foo Information Entry N: The last, if present."),
        ),
        entry(320, "Short Foo"),
        entry(599, "Long Foo"),
    )
    (found,) = [s for s in spec.structures if s.source.figure_nr == 598]
    found.fields[1].values = [
        Entry(value=f"{code}h", value_column="value", name=name)
        for code, name in enumerate(("Reserved", "Short foo entry", "Long foo entry"))
    ]
    assert cases_of(resolve(spec), 598) == [selected, selected]


@pytest.mark.parametrize(
    "ranged, sizes, expected",
    [
        ("(FS+3):03", "the bytes of the FV field", ["FS + 1 bytes"]),
        ("(FS+2):03", "the bytes of the FV field", []),
        ("(FS+12):03", "the Foo Value (FV) field", ["FS + 10 bytes"]),
        ("(FS+3):03", "the Bar field, which precedes the FV field", ["FS + 1 bytes"]),
        ("(FS+3):03", "the Bar field", []),
        ("(FS+3):03", "the FV field. This is a 0's based value", []),
        ("(2*FS+3):03", "the FV field", []),
    ],
)
def test_a_range_of_another_length_than_the_size_of_its_field_is_an_erratum(
    ranged, sizes, expected
):
    """HMACV of Base 2.4 Figure 689 is HMACS bytes, and its range is HMACS + 1 bytes
    long. The range of KXV of Figure 875 is KXVLEN + 10 bytes long."""

    spec = document_of(
        figure_of(
            689,
            "Foo Request",
            ("Bytes", "Description"),
            ("01:00", f"Foo Size (FS): The size in bytes of {sizes}."),
            ("02", "Bar: The bar."),
            (ranged, "Foo Value (FV): The value."),
        )
    )
    found = [e for e in spec.errata if e.code == "range"]
    assert [e.message.split(": ")[-1].split(",")[0] for e in found] == expected
    assert [e.found for e in found] == [ranged] * len(expected)


@pytest.mark.parametrize(
    "ranged, expected",
    [
        ("(FL + 3):04", ("FL", 1)),
        ("(FL*4)+3:04", ("FL", 4)),
        ("FL*128 KiB + 3:04", ("FL", 131072)),
        ("GL+FL+3:GL+4", ("FL", 1)),
        ("IL+3:04", ("GF.IL", 1)),
        ("FL+4:04", (None, None)),
        ("FL-1:04", (None, None)),
        ("FL+GL+3:04", (None, None)),
        ("FL-GL+3:04", (None, None)),
        ("GL*FL+3:04", (None, None)),
        ("ZL+3:04", (None, None)),
        ("XL+3:04", (None, None)),
        ("07:04", (None, None)),
        ("Variable:04", (None, None)),
    ],
)
def test_a_field_as_long_as_the_value_of_another_field_names_that_field(
    ranged, expected
):
    """NID of Base 2.4 Figure 342, at "(NIDL + 3):04", is NIDL bytes. HMACV of Figure
    689 is a byte longer than HMACS, ZL is 0's based, and XL is of no field."""

    from senfd.documents.spec import Bits, resolve
    from senfd.query import array_and_structure

    spec = document_of(
        figure_of(
            342,
            "Foo Descriptor",
            ("Bytes", "Description"),
            ("0", "Foo Length (FL): The foo length."),
            ("1", "Goo Length (GL): The goo length."),
            ("2", "Zoo Length (ZL): The zoo length. This is a 0's based value."),
            ("3", "Goo Flags (GF): The flags."),
            (ranged, "Foo Bytes (FB): The bytes."),
        )
    )
    flags = spec.structures[0].fields[3]
    flags.fields = [
        Bits.model_validate(
            flags.model_dump() | {"name": "Inner", "acronym": "IL", "unit": "bits"}
        )
    ]
    # A second resolve, as of a merged document, makes the same of the fields
    field = resolve(spec).structures[0].fields[4]
    assert (field.length_by, field.length_scale) == expected
    told = [t for t in array_and_structure(field) if t.startswith("as many bytes")]
    by, scale = expected
    times = f" times {scale}" if scale != 1 else ""
    assert told == ([f"as many bytes as the value of {by}{times}"] if by else [])


def test_an_array_has_the_maximum_its_counting_field_states_in_other_words():
    """NUMCIDS of Base 2.4 Figure 139: "There may be up to 2,047 identifiers in the
    list." """

    spec = document_of(
        figure_of(
            139,
            "Foo Identifier List",
            ("Bytes", "Description"),
            (
                "01:00",
                "Number of Foo Identifiers (NUMFIDS): There may be up to 2,047 "
                "identifiers in the list.",
            ),
            ("03:02", "Foo Identifier 0: The first."),
            ("...", ""),
            ("2*NUMFIDS + 1:2*NUMFIDS", "Foo Identifier NUMFIDS-1: The last."),
        ),
    )
    arrays = [f.array for f in spec.structures[0].fields if f.array]
    assert {(a.counted_by, a.maximum) for a in arrays} == {("NUMFIDS", 2047)}


def test_an_array_counted_by_a_0s_based_field_says_so():
    """NP of NVM 1.3 Figure 117 is a 0's based value and counts "Rate Limiting Port
    NP"; NUMP of Base 2.4 Figure 291 is 0's based too, and its last entry is
    "Personality NUMP-1", a candidate erratum"""

    spec = document_of(
        figure_of(
            117,
            "Foo Port List",
            ("Bytes", "Description"),
            ("01:00", "Number of Ports (NP): How many. This is a 0's based value."),
            ("07:02", "Reserved"),
            ("15:08", "Foo Port 0: The first."),
            ("...", ""),
            ("8*NP + 15:8*NP + 8", "Foo Port NP: The last."),
        ),
        figure_of(
            291,
            "Foo Personality List",
            ("Bytes", "Description"),
            ("01:00", "Number of Personalities (NUMP): This is a 0's based value."),
            ("07:02", "Reserved"),
            ("15:08", "Personality 0: The first."),
            ("...", ""),
            ("8*NUMP + 7:8*NUMP", "Personality NUMP-1: The last."),
        ),
    )
    ports, personalities = spec.structures
    for structure, counter in ((ports, "NP"), (personalities, "NUMP")):
        arrays = [f.array for f in structure.fields if f.array]
        assert {(a.counted_by, a.counted_from_zero) for a in arrays} == {
            (counter, True)
        }
    (erratum,) = [e for e in spec.errata if e.code == "range"]
    assert (erratum.source.figure_nr, erratum.found) == (291, "Personality NUMP-1")


def test_an_array_ending_in_a_formula_has_the_maximum_its_figure_s_text_states():
    """ZNS 1.5 Figure 47 gives the last Zone Identifier as "Zone Identifier
    NZID-1", at a formula; the paragraph before it says the log page holds
    "up to 511 Zone Identifier entries", and Base 2.4 says "up to 511 Lost
    Host Communication Entries" of entries named in the singular"""

    from senfd.documents.spec import Array, Bits, maxima_of

    def entry(name, index):
        return Bits(
            name=f"{name} {index}",
            unit="bytes",
            range="15:08",
            role="field",
            kind="span",
            upper=15,
            lower=8,
            width=8,
            array=Array(name=name, index=index, first=0, stride=8, lower=8),
        )

    zones = [entry("Zone Identifier", 0), entry("Zone Identifier", None)]
    lost = [entry("Lost Host Communication Entry", 0)]
    counted = [entry("Foo", 0)]
    counted[0].array.count = 4
    maxima_of(
        zones + lost + counted,
        [
            "This log page contains a Zone Identifier List with up to 511 Zone "
            "Identifier entries. It is defined in Figure 47.",
            "A header followed by a list of up to 511 Lost Host Communication "
            "Entries, as in Figure 47.",
            "Up to 9 Foo entries.",
        ],
    )
    assert [f.array.maximum for f in zones + lost + counted] == [511, 511, 511, None]


def test_a_field_is_linked_to_the_structure_of_the_section_it_cites():
    """VER of Identify Controller "contains the value reported in the Version
    property (i.e., VS property) defined in section 3.1.4.2", where Figure 37
    lays out VS; it cites no figure"""

    def in_section(figure, section):
        figure.section = section
        return figure

    spec = document_of(
        in_section(
            figure_of(
                1,
                "Foo Register",
                ("Bits", "Description"),
                ("31:16", "Major (MJR): The major."),
                ("15:00", "Minor (MNR): The minor."),
            ),
            "3.1",
        ),
        in_section(
            figure_of(
                2,
                "Identify - Foo Data Structure",
                ("Bytes", "Description"),
                ("03:00", "Version (VER): The value of VS defined in section 3.1."),
                ("05:04", "Short (SH): A value defined in section 3.1."),
                ("09:08", "Domain (DID): Reported in the list of section 3.2."),
            ),
            "5.1",
        ),
        in_section(
            figure_of(
                3,
                "Command Dword 11 - Foo Specific Identifier",
                ("Bits", "Description"),
                ("15:00", "Domain (DID): The domain."),
            ),
            "3.2",
        ),
    )
    ver, short, domain = spec.structures[1].fields
    assert ver.structure is not None and ver.structure.figure_nr == 1
    assert short.structure is None
    # A structure of the field alone, as DID of a CNS Specific Identifier
    assert domain.structure is None


def test_a_field_is_linked_to_the_structure_its_name_captions_in_its_section():
    """CATTR of each range of NVM 1.3 Figure 47, in section 3.3.3, has no
    description; Figure 48 of section 3.3.3.2 lays out the "Dataset
    Management - Context Attributes" """

    def in_section(figure, section):
        figure.section = section
        return figure

    spec = document_of(
        in_section(
            figure_of(
                1,
                "Foo - Range Definition",
                ("Bytes", "Description"),
                ("03:00", "Context Attributes (CATTR)"),
                ("07:04", "Length (LEN)"),
            ),
            "3.3",
        ),
        in_section(
            figure_of(
                2,
                "Foo - Context Attributes",
                ("Bits", "Description"),
                ("31:08", "Size (SZ): The size."),
                ("07:00", "Flags (FL): The flags."),
            ),
            "3.3.2",
        ),
        in_section(
            figure_of(
                3,
                "Bar - Length",
                ("Bits", "Description"),
                ("31:00", "Length (LEN): The length."),
            ),
            "4.1",
        ),
    )
    cattr, length = spec.structures[0].fields
    assert cattr.structure is not None and cattr.structure.figure_nr == 2
    assert length.structure is None


def test_a_case_by_a_field_of_another_figure_has_the_numbers_of_its_codes():
    """The cases of DPTR of Base 2.4 Figure 93 are by PSDT of CDW0, which
    another figure lays out; "00b", "01b" and "10b" are codes, and the ranges of the
    fields of each case are relative to DPTR"""

    from senfd.tables import Cell, Table

    def table(*texts):
        from senfd.tables import Row

        return Table(rows=[Row(cells=[Cell(text=t) for t in row]) for row in texts])

    described = Cell(
        text=(
            "Data Pointer (DPTR): The data.\n"
            "If CDW0.PSDT is cleared to 00b, then the definition of this field is:\n"
            "If CDW0.PSDT is set to 01b or 10b, then the definition of this field is:"
        ),
        tables=[
            table(
                ("39:32", "PRP Entry 2 (PRP2): The second."),
                ("31:24", "PRP Entry 1 (PRP1): The first."),
            ),
            table(("39:24", "SGL Entry 1 (SGL1): The first segment.")),
        ],
    )
    spec = document_of(
        figure_of(
            1,
            "Foo Command Format",
            ("Bytes", "Description"),
            ("23:00", "Foo (F): Foo."),
            ("39:24", described),
        )
    )
    dptr = spec.structures[0].fields[1]
    assert [
        (c.selector, [(w.name, w.value) for w in c.when], [f.acronym for f in c.fields])
        for c in dptr.cases
    ] == [
        ("PSDT", [("00b", 0)], ["PRP2", "PRP1"]),
        ("PSDT", [("01b", 1), ("10b", 2)], ["SGL1"]),
    ]
    # The figure gives the ranges of the cases' fields in the structure; the data model
    # gives them in DPTR
    assert [[(f.upper, f.lower, f.range) for f in c.fields] for c in dptr.cases] == [
        [(15, 8, "15:08"), (7, 0, "07:00")],
        [(15, 0, "15:00")],
    ]


def test_the_data_pointer_of_a_command_has_the_cases_of_the_common_one():
    """
    DPTR of the Common Command Format, Base 2.4 Figure 93, gives the cases by PSDT in
    bytes of DPTR. DPTR of a command, as of Read at bits 127:00 of NVM 1.3 Figure 51,
    has those cases in bits, also where it is not used under a condition, as of Set
    Features. DPTR of SLM 1.3 Memory Fill is not used and has none.
    """

    from senfd.tables import Cell, Row, Table

    described = Cell(
        text=(
            "Data Pointer (DPTR): The data.\n"
            "If CDW0.PSDT is cleared to 00b, then the definition of this field is:\n"
            "If CDW0.PSDT is set to 01b or 10b, then the definition of this field is:"
        ),
        tables=[
            Table(
                rows=[
                    Row(
                        cells=[Cell(text="39:32"), Cell(text="PRP Entry 2 (PRP2): 2.")]
                    ),
                    Row(
                        cells=[Cell(text="31:24"), Cell(text="PRP Entry 1 (PRP1): 1.")]
                    ),
                ]
            ),
            Table(
                rows=[
                    Row(cells=[Cell(text="39:24"), Cell(text="SGL Entry 1 (SGL1): 1.")])
                ]
            ),
        ],
    )
    spec = document_of(
        figure_of(
            1,
            "Common Command Format",
            ("Bytes", "Description"),
            ("23:00", "Foo (F): Foo."),
            ("39:24", described),
        ),
        figure_of(
            2,
            "Opcodes for Foo Commands",
            ("Combined Opcode", "Command"),
            ("02h", "Foo Read"),
            ("0Eh", "Foo Fill"),
        ),
        figure_of(
            3,
            "Foo Read - Data Pointer",
            ("Bits", "Description"),
            (
                "127:00",
                "Data Pointer (DPTR): Where data goes. Refer to Figure 1. If no data "
                "structure is used, then this field is not used.",
            ),
        ),
        figure_of(
            4,
            "Foo Fill - Data Pointer",
            ("Bits", "Description"),
            ("127:00", "Data Pointer (DPTR): This field is not used."),
        ),
    )
    commands = spec.command_sets["foo"].commands
    (read,) = commands["foo_read"].sqe[0].fields
    assert [
        (
            c.selector,
            [w.value for w in c.when],
            [(f.acronym, f.range) for f in c.fields],
        )
        for c in read.cases
    ] == [
        ("PSDT", [0], [("PRP2", "127:64"), ("PRP1", "63:00")]),
        ("PSDT", [1, 2], [("SGL1", "127:00")]),
    ]
    assert {f.unit for c in read.cases for f in c.fields} == {"bits"}
    (fill,) = commands["foo_fill"].sqe[0].fields
    assert fill.cases == []
    # Resolving again gives the same cases
    from senfd.documents.spec import resolve

    assert resolve(spec.model_copy(deep=True)).command_sets == spec.command_sets


def test_the_fabrics_commands_are_operations_of_one_command_by_fctype():
    """
    Base 2.4 Figure 29 lists each Fabrics command with the opcode 7Fh and its Fabrics
    Command Type. Connect has its submission queue entry, its response and its data in
    Figures 635, 637 and 636, and Figure 96 lays out Command Dword 0 of every Fabrics
    command.
    """

    spec = document_of(
        figure_of(
            1,
            "Fabrics Command Support Requirements",
            ("Command", "Opcode", "Fabrics Command Type", "Reference"),
            ("Foo Set", "7Fh", "00h", "6.6"),
            ("Foo Connect", "7Fh", "01h", "6.3"),
            ("Vendor Specific", "7Fh", "C0h to FFh", ""),
        ),
        figure_of(
            2,
            "Foo Connect Command - Submission Queue Entry",
            ("Bytes", "Description"),
            ("03:00", "Command Dword 0 (CDW0): Refer to Figure 3."),
            ("04", "Fabrics Command Type (FCTYPE): Set to 01h."),
            ("23:05", "Reserved"),
            ("63:24", "Foo Specific (FOOS): The rest."),
        ),
        figure_of(
            3,
            "Fabrics Command - Command Dword 0",
            ("Bits", "Description"),
            ("31:16", "Command Identifier (CID): The identifier."),
            ("15:08", "Reserved"),
            ("07:00", "Opcode (OPC): Set to 7Fh."),
        ),
        figure_of(
            4,
            "Foo Connect Response",
            ("Bytes", "Description"),
            ("01:00", "Foo Status Specific (FSS): The status."),
            ("15:02", "Reserved"),
        ),
        figure_of(
            5,
            "Foo Connect Command - Data",
            ("Bytes", "Description"),
            ("15:00", "Host Identifier (HOSTID): The host."),
        ),
    )
    fabrics = spec.command_sets["fabrics"]
    assert (fabrics.name, fabrics.title, fabrics.kind) == (
        "Fabrics",
        "Fabrics Command Set",
        "fabrics",
    )
    (command,) = fabrics.commands.values()
    assert (command.name, command.opcode) == ("Fabrics", 0x7F)
    assert [d.source.figure_nr for d in command.sqe] == [3]
    assert not any(d.code == "dwords-unassigned" for d in spec.diagnostics)
    assert [(o.name, o.selectors) for o in command.operations] == [
        ("Foo Set", {"FCTYPE": 0}),
        ("Foo Connect", {"FCTYPE": 1}),
    ]
    connect = command.operations[1]
    (sqe,) = connect.sqe
    assert (sqe.lower, sqe.upper, sqe.source.figure_nr) == (0, 15, 2)
    assert [(f.acronym, f.unit, f.range) for f in sqe.fields] == [
        ("CDW0", "bits", "31:00"),
        ("FCTYPE", "bits", "39:32"),
        (None, "bits", "191:40"),
        ("FOOS", "bits", "511:192"),
    ]
    assert [(f.acronym, f.range) for f in sqe.fields[0].fields] == [
        ("CID", "31:16"),
        (None, "15:08"),
        ("OPC", "07:00"),
    ]
    assert sqe.fields[1].fields == []
    (cqe,) = connect.cqe
    assert (cqe.lower, cqe.upper) == (0, 3)
    data = next(s for s in spec.structures if s.source.figure_nr == 5)
    assert connect.structures == [data.key]
    assert command.operations[0].sqe == []


def test_a_caption_condition_naming_a_field_compares_the_field_of_that_name():
    """
    Base 2.4 Figure 201, in a section below that of Get Features, lays out Dword 0 of
    the completion queue entry when Select is set to 11b; Select is SEL of Get
    Features Command Dword 10
    """

    opcodes = figure_of(
        1,
        "Opcodes for Foo Commands",
        ("Combined Opcode", "Command"),
        ("0Ah", "Foo Get"),
    )
    dword = figure_of(
        2,
        "Foo Get - Command Dword 10",
        ("Bits", "Description"),
        ("31:02", "Reserved"),
        ("01:00", "Select (SEL): What to get."),
    )
    data = figure_of(
        3,
        "Foo Get Data when Select is set to 11b",
        ("Bits", "Description"),
        ("31:00", "Foo Value (FV): The value."),
    )
    dword.section, data.section = "5.2", "5.2.1"
    spec = document_of(opcodes, dword, data)
    (structure,) = [s for s in spec.structures if s.source.figure_nr == 3]
    assert structure.condition == "Select is set to 11b"
    assert structure.selected_when is not None
    assert structure.selected_when.model_dump() == {
        "field": "SEL",
        "comparison": "==",
        "value": 3,
    }


def test_a_layout_headed_bits_whose_wide_fields_lie_within_bytes_is_of_bytes():
    """
    Base 2.4 Figure 372 heads its ranges "Bits", and gives ENSID at 35:32 and ENSNQN at
    291:36, 256 units from unit 36, which no integer of bits holds; the ranges are
    bytes, and the heading is a candidate erratum
    """

    spec = document_of(
        figure_of(
            372,
            "Foo Associate Data Structure",
            ("Bits", "Description"),
            ("31:00", "Padding (PAD): Cleared to 0h."),
            ("35:32", "Foo Namespace ID (FNSID): The namespace."),
            ("291:36", "Foo Subsystem NQN (FSNQN): The subsystem."),
            ("295:292", "Reserved"),
        )
    )
    (structure,) = spec.structures
    assert structure.unit == "bytes"
    assert {f.unit for f in structure.fields} == {"bytes"}
    assert structure.size == 296
    assert [(e.code, e.found) for e in spec.errata] == [("unit", "Bits")]
    assert "FSNQN" in spec.errata[0].message


def test_a_figure_a_description_gives_as_an_example_lays_out_nothing_of_it():
    """PRP1 of the Common Command Format is "the first PRP entry for the
    command; or a PRP List pointer, depending on the command (e.g., the
    Create I/O Completion Queue command (refer to Figure 571))": the PRP
    Entry 1 of that one command"""

    spec = document_of(
        figure_of(
            1,
            "Foo Command Format",
            ("Bytes", "Description"),
            (
                "07:00",
                "PRP Entry 1 (PRP1): The first PRP entry, depending on the "
                "command (e.g., the Create Foo command (refer to Figure 2)).",
            ),
            ("15:08", "Bar Entry (BE): The entry as in Figure 2."),
        ),
        figure_of(
            2,
            "Create Foo - PRP Entry 1",
            ("Bits", "Description"),
            ("63:12", "Base (BASE): The base."),
            ("11:00", "Reserved"),
        ),
    )
    prp1, bar = spec.structures[0].fields
    assert prp1.structure is None
    assert bar.structure is not None and bar.structure.figure_nr == 2


def test_a_field_citing_a_section_of_several_formats_is_linked_to_the_general():
    """SGL1 of the Common Command Format cites "section 4.3.2", which lays out
    the Generic SGL Descriptor Format, Base 2.4 Figure 116, and six SGL
    descriptors as wide, each of which divides the bytes the generic format
    divides"""

    def in_section(figure, section):
        figure.section = section
        return figure

    spec = document_of(
        in_section(
            figure_of(
                1,
                "Generic Foo Descriptor Format",
                ("Bytes", "Description"),
                ("14:00", "Descriptor Type Specific (DTS): Specific."),
                ("15", "Foo Identifier (FID): The type."),
            ),
            "4.3",
        ),
        in_section(
            figure_of(
                2,
                "Foo Data Block descriptor",
                ("Bytes", "Description"),
                ("07:00", "Address (ADDR): The address."),
                ("14:08", "Length (LEN): The length."),
                ("15", "Foo Identifier (FID): The type."),
            ),
            "4.3",
        ),
        in_section(
            figure_of(
                3,
                "Foo Segment descriptor",
                ("Bytes", "Description"),
                ("07:00", "Address (ADDR): The address."),
                ("10:08", "Length (LEN): The length."),
                ("14:11", "Key (KEY): The key."),
                ("15", "Foo Identifier (FID): The type."),
            ),
            "4.3",
        ),
        in_section(
            figure_of(
                4,
                "Foo Command Format",
                ("Bytes", "Description"),
                (
                    "15:00",
                    "Foo Entry 1 (FOO1): Refer to section 4.3 for the descriptors.",
                ),
            ),
            "5.1",
        ),
    )
    (foo1,) = spec.structures[3].fields
    assert foo1.structure is not None and foo1.structure.figure_nr == 1


def test_a_figure_cited_for_another_field_lays_out_none_of_this_one():
    """MAXPIDS of Base 2.4 Figure 294 cites Figure 656 for NPID, whose bound it
    holds; IOSQPRP1 of Figure 433 holds the contents of PRP1, and is laid out by
    the figure it cites for PRP1"""

    spec = document_of(
        figure_of(
            1,
            "Foo Configuration Descriptor",
            ("Bytes", "Description"),
            (
                "01:00",
                "Max Foo Identifiers (MAXFID): The maximum value allowed in the "
                "Number of Foo Identifiers (NFID) field (refer to Figure 2).",
            ),
            (
                "03:02",
                "Foo Pointer (FOOP1): This field contains the contents of the "
                "Bar Pointer (BARP) field (refer to Figure 2).",
            ),
        ),
        figure_of(
            2,
            "Foo Operation Specific",
            ("Bits", "Description"),
            ("15:00", "Number of Foo Identifiers (NFID): How many."),
        ),
    )
    fields = {f.acronym: f for f in spec.structures[0].fields}
    assert fields["MAXFID"].structure is None and fields["MAXFID"].fields == []
    assert fields["FOOP1"].structure is not None
    assert fields["FOOP1"].structure.figure_nr == 2


def test_a_numbered_field_is_linked_to_the_structure_its_name_captions():
    """PRP1 and PRP2 of the Common Command Format are "PRP Entry 1" and "PRP
    Entry 2", and Base 2.4 Figure 111 is "PRP Entry - Page Base Address and
    Offset"; neither description cites it"""

    spec = document_of(
        figure_of(
            1,
            "Bar Entry - Page Base Address and Offset",
            ("Bits", "Description"),
            ("63:00", "Page Base Address and Offset (PBAO): The address."),
        ),
        figure_of(
            2,
            "Foo Command Format",
            ("Bytes", "Description"),
            ("07:00", "Bar Entry 1 (BAR1): The first entry for the command."),
            ("15:08", "Bar Entry 2 (BAR2): The second entry."),
            ("19:16", "Bar Entry 3 (BAR3): Narrower than an entry."),
            ("21:20", "Foo Identifier 0: The first."),
        ),
        figure_of(
            3,
            "Foo Identifier - Log Specific Identifier",
            ("Bits", "Description"),
            ("15:00", "Foo Identifier (FID): The identifier."),
        ),
    )
    bar1, bar2, bar3, foo0 = spec.structures[1].fields
    assert bar1.structure is not None and bar1.structure.figure_nr == 1
    assert bar2.structure is not None and bar2.structure.figure_nr == 1
    assert bar3.structure is None
    # A structure of the field alone, as the Controller Identifier - Log
    # Specific Identifier for an entry of the Controller List
    assert foo0.structure is None


def test_a_field_referring_to_a_figure_has_the_link_of_the_field_there():
    """SGL1 of Authentication Receive, Base 2.4 Figure 631, says only "Refer
    to Figure 95.", the Fabrics Command SQE, whose SGL1 is at the same bytes"""

    spec = document_of(
        figure_of(
            1,
            "Foo Descriptor",
            ("Bytes", "Description"),
            ("07:00", "Address (ADDR): The address."),
            ("15:08", "Length (LEN): The length."),
        ),
        figure_of(
            2,
            "Foo Command SQE",
            ("Bytes", "Description"),
            ("23:00", "Other (OTH): Other."),
            ("39:24", "Foo Entry 1 (FOO1): A Foo Descriptor as in Figure 1."),
        ),
        figure_of(
            3,
            "Foo Receive Command SQE",
            ("Bytes", "Description"),
            ("23:00", "Other (OTH): Refer to Figure 2."),
            ("39:24", "Foo Entry 1 (FOO1): Refer to Figure 2."),
        ),
        figure_of(
            4,
            "Bar List",
            ("Bytes", "Description"),
            ("15:00", "Bar Record 0: The first, as in Figure 5."),
        ),
        figure_of(
            5,
            "Foo List",
            ("Bytes", "Description"),
            ("15:00", "Foo Descriptor 0: A Foo Descriptor as in Figure 1."),
            ("31:16", "Foo Descriptor 1: A Foo Descriptor as in Figure 1."),
        ),
    )
    other, foo1 = spec.structures[2].fields
    assert foo1.structure is not None and foo1.structure.figure_nr == 1
    assert other.structure is None
    # A field without an acronym is no field of the figure referred to
    (foo0,) = spec.structures[3].fields
    assert foo0.structure is None


def selections_document():
    """Base with a CNS table and a table of Command Set Identifiers, and two
    command set documents, each with its own CNS table"""

    from senfd.documents.spec import Entry, Source, Structure, Values

    base = "NVM Express Base Specification, Revision 2-4"
    foo = "NVM Express Foo Command Set Specification, Revision 1-3"
    bar = "NVM Express Bar Command Set Specification, Revision 1-4"

    def structure(document, figure_nr, section, name, kind="data_structure"):
        return Structure(
            name=name,
            kind=kind,
            unit="bytes",
            source=Source(document=document, figure_nr=figure_nr, section=section),
        )

    def cns(document, figure_nr, rows):
        return Values(
            kind="cns_values",
            name="Identify",
            columns=["cns_value", "description", "reference", "csi"],
            entries=[
                Entry(
                    value=value,
                    value_column="cns_value",
                    columns={"reference": reference, "csi": csi},
                )
                for value, reference, csi in rows
            ],
            source=Source(document=document, figure_nr=figure_nr),
        )

    document = SpecDocument()
    document.structures = [
        structure(base, 338, "5.1", "Identify Controller"),
        structure(base, 339, "5.1", "Power State Descriptor"),
        structure(base, 333, "5.1", "Identify - Command Dword 10", "command_dword"),
        structure(foo, 123, "4.1", "Identify Namespace"),
        structure(foo, 127, "4.2", "Foo Specific Identify Namespace (CSI 00h)"),
        structure(bar, 42, "5.2", "Bar Specific Identify Namespace"),
    ]
    document.values = [
        cns(
            base,
            336,
            [
                ("01h", "5.1", "N"),
                ("00h", "NVM Express Foo Command Set Specification", "N"),
                ("05h", "5.9", "Y"),
                ("07h", "5.8", "N"),
            ],
        ),
        Values(
            kind="other",
            name="Command Set Identifiers",
            columns=["value", "command_set"],
            entries=[
                Entry(value="00h", value_column="value", name="Foo Command Set"),
                Entry(value="01h", value_column="value", name="Bar Command Set"),
                Entry(value="02h", value_column="value", name="Baz Command Set"),
            ],
            source=Source(document=base, figure_nr=337),
        ),
        cns(foo, 122, [("00h", "4.1", "N"), ("05h", "4.2", "Y")]),
        cns(bar, 41, [("05h", "5.2", "Y")]),
    ]
    return document, base, foo, bar


def test_a_cns_value_selects_the_structures_of_the_section_its_reference_cites():
    """CNS 01h of Base 2.4 Figure 336 cites section 5.2.13.2.1, which lays
    out the Identify Controller data structure and its Power State
    Descriptor; the dwords of the Identify command are no structure it
    selects"""

    from senfd.documents.spec import link_selections

    document, base, foo, bar = selections_document()
    link_selections(document)
    by_value = {e.value: e for e in document.values[0].entries}
    assert [s.figure_nr for s in by_value["01h"].selects] == [338, 339]
    # A section without a structure
    assert by_value["07h"].selects == []


def test_a_cns_value_selects_the_structures_of_the_same_value_in_a_document_it_cites():
    """CNS 00h of Base 2.4 cites the NVM Command Set Specification, whose
    own CNS 00h cites its section of the Identify Namespace data structure"""

    from senfd.documents.spec import link_selections

    document, base, foo, bar = selections_document()
    link_selections(document)
    by_value = {e.value: e for e in document.values[0].entries}
    assert [(s.document, s.figure_nr) for s in by_value["00h"].selects] == [(foo, 123)]


def test_a_cns_value_the_csi_selects_has_the_structures_of_each_command_set():
    """CNS 05h of Base 2.4 is "I/O Command Set specific Identify Namespace",
    with Y in its CSI column, and Base has no structure of it; each command
    set that the Command Set Identifiers of Figure 337 name has its own"""

    from senfd.documents.spec import link_selections

    document, base, foo, bar = selections_document()
    link_selections(document)
    csis = document.values[1].entries
    assert [e.document for e in csis] == [foo, bar, None]
    by_value = {e.value: e for e in document.values[0].entries}
    assert [(s.document, s.figure_nr) for s in by_value["05h"].selects] == [
        (foo, 127),
        (bar, 42),
    ]
    # The command sets' own CNS 05h select their own structure only
    assert [s.figure_nr for s in document.values[2].entries[1].selects] == [127]


def test_a_table_of_status_values_has_the_status_code_type_and_scope_of_its_caption():
    """Base 2.4 Figure 105 is "Status Code - Command Specific Status Values, I/O
    Command Set Specific", of Status Code Type 1h; Figure 107 is "Status Code - Media
    and Data Integrity Error Values" of 2h"""

    spec = document_of(
        figure_of(
            105,
            "Status Code - Command Specific Status Values, I/O Command Set Specific",
            ("Value", "Description"),
            ("80h", "Foo Conflict"),
        ),
        figure_of(
            107,
            "Status Code - Media and Data Integrity Error Values",
            ("Value", "Description"),
            ("81h", "Foo Fault"),
        ),
        figure_of(
            108,
            "Status Code - Path Related Status Values",
            ("Value", "Description"),
            ("00h", "Foo Path Error"),
        ),
    )
    assert [(v.status_code_type, v.status_scope) for v in spec.values] == [
        (1, "io_command_set"),
        (2, None),
        (3, None),
    ]


def test_a_layout_captioned_as_status_values_is_the_data_structure_of_its_feature():
    """Base 2.4 Figure 528 lays out the address of feature 78h, in the section of
    the feature, and has the caption of the status values of Set Features"""

    figure = figure_of(
        528,
        "Set Features - Command Specific Status Values",
        ("Bytes", "Description"),
        ("03:00", "Reserved"),
        ("511:04", "Foo Address (FADDR): The address."),
    )
    figure.section, figure.section_title = "1.2", "Foo Address (Feature Identifier 78h)"
    spec = document_of(figure)

    (structure,) = spec.structures
    assert (structure.name, structure.kind, structure.size) == (
        "Foo Address",
        "data_structure",
        512,
    )
    (erratum,) = [e for e in spec.errata if e.code == "caption"]
    assert erratum.source.figure_nr == 528


def test_a_command_has_the_tables_of_status_values_its_name_captions():
    """Base 2.4 Figure 331, "Get Log Page - Command Specific Status Values",
    gives the status values of Get Log Page"""

    from senfd.documents.spec import (
        Command,
        CommandSet,
        Source,
        Values,
        link_selections,
    )

    document = SpecDocument()
    document.command_sets = {
        "admin": CommandSet(
            name="Admin",
            commands={
                "get_log_page": Command(
                    name="Get Log Page",
                    opcode=2,
                    source=Source(document="Base", figure_nr=1),
                ),
                "identify": Command(
                    name="Identify",
                    opcode=6,
                    source=Source(document="Base", figure_nr=1),
                ),
                "foo_zoning_lookup": Command(
                    name="Foo Zoning Lookup",
                    opcode=7,
                    source=Source(document="Base", figure_nr=1),
                ),
            },
        )
    }
    document.values = [
        Values(
            kind="status_values",
            name="Get Log Page",
            source=Source(document="Base", figure_nr=331),
        ),
        Values(
            kind="status_values",
            name="Generic Command",
            source=Source(document="Base", figure_nr=104),
        ),
        # As "Fabric Zoning Lookup (FZL) - Command Specific Status Values"
        Values(
            kind="status_values",
            name="Foo Zoning Lookup (FZL)",
            source=Source(document="Base", figure_nr=604),
        ),
    ]
    link_selections(document)
    commands = document.command_sets["admin"].commands
    assert [s.figure_nr for s in commands["get_log_page"].status_values] == [331]
    assert commands["identify"].status_values == []
    assert [s.figure_nr for s in commands["foo_zoning_lookup"].status_values] == [604]


def test_a_command_has_each_status_value_whose_commands_affected_name_it():
    """Base 2.4 Figure 104 gives 00h, Completion Queue Invalid, for Create
    I/O Submission Queue; ZNS 1.5 Figure 11 names Read, a command of NVM
    1.3 alone, with the footnote marker of "Read1" """

    from senfd.documents.spec import (
        Command,
        CommandSet,
        Entry,
        Source,
        ValueLink,
        Values,
        link_selections,
    )

    def command(name, document):
        return Command(
            name=name, opcode=1, source=Source(document=document, figure_nr=1)
        )

    document = SpecDocument()
    document.command_sets = {
        "admin": CommandSet(
            name="Admin",
            commands={"create": command("Create I/O Submission Queue", "Base")},
        ),
        "nvm": CommandSet(
            name="NVM",
            commands={"read": command("Read", "NVM"), "write": command("Write", "NVM")},
        ),
        "kv": CommandSet(name="KV", commands={"read": command("Read", "KV")}),
    }
    base = Source(document="Base", figure_nr=104)
    zns = Source(document="ZNS", figure_nr=11)
    document.values = [
        Values(
            kind="status_values",
            name="Status Code",
            source=base,
            entries=[
                Entry(
                    value="00h",
                    name="Completion Queue Invalid",
                    columns={"commands_affected": "Create I/O Submission Queue"},
                ),
                Entry(value="01h", columns={"commands_affected": "NOTE 1"}),
            ],
        ),
        Values(
            kind="status_values",
            name="Status Code",
            source=zns,
            entries=[
                Entry(value="B8h", columns={"commands_affected": "Read1, Write"}),
            ],
        ),
    ]
    link_selections(document)
    commands = document.command_sets

    assert commands["admin"].commands["create"].status_codes == [
        ValueLink(source=base, field="Status Code", value="00h")
    ]
    linked = [ValueLink(source=zns, field="Status Code", value="B8h")]
    assert commands["nvm"].commands["write"].status_codes == linked
    # Read is a command of NVM and of KV, so the ZNS table links neither,
    # and an NVM table links the Read of NVM
    assert commands["nvm"].commands["read"].status_codes == []
    nvm = Source(document="NVM", figure_nr=19)
    document.values.append(
        Values(
            kind="status_values",
            name="Status Code",
            source=nvm,
            entries=[Entry(value="80h", columns={"commands_affected": "Read"})],
        )
    )
    link_selections(document)
    own = [ValueLink(source=nvm, field="Status Code", value="80h")]
    assert commands["nvm"].commands["read"].status_codes == own
    assert commands["kv"].commands["read"].status_codes == []
    document.values.pop()
    del commands["kv"]
    link_selections(document)
    assert commands["nvm"].commands["read"].status_codes == linked


def test_a_case_selected_by_a_field_of_another_figure_links_that_figure():
    """DPTR of Base 2.4 Figure 93 has cases by "CDW0.PSDT", and CDW0 of
    Figure 93 is laid out by Figure 92, which has PSDT"""

    from senfd.documents.spec import (
        Bits,
        Case,
        Selected,
        Source,
        Structure,
        link_selectors,
    )

    def bits(acronym, unit="bits", **more):
        return Bits(
            unit=unit,
            upper=1,
            lower=0,
            range="1:0",
            acronym=acronym,
            name=acronym,
            role="field",
            kind="span",
            width=2,
            **more,
        )

    def structure(figure_nr, fields):
        return Structure(
            name=f"Figure {figure_nr}",
            kind="data_structure",
            unit="bytes",
            source=Source(document="Base", figure_nr=figure_nr),
            fields=fields,
        )

    cdw0 = structure(92, [bits("PSDT"), bits("OPC")])
    by = [Case(selector="PSDT", when=[Selected(name="00b", value=0)])]
    own = [Case(selector="OPC", when=[Selected(name="00b", value=0)])]
    unlinked = [Case(selector="PSDT", when=[Selected(name="00b", value=0)])]
    common = structure(
        93,
        [
            bits("CDW0", unit="bytes", structure=cdw0.source),
            bits("OPC"),
            bits("DPTR", description="If CDW0.PSDT is cleared to 00b", cases=by),
            bits("MPTR", description="If OPC is 00b", cases=own),
            bits("CDW2", description="If CDW3.PSDT is 00b", cases=unlinked),
        ],
    )
    document = SpecDocument()
    document.structures = [cdw0, common]
    link_selectors(document)

    assert by[0].selector_in == cdw0.source
    # OPC is a field of the case's own figure, and CDW3 is none
    assert own[0].selector_in is None
    assert unlinked[0].selector_in is None


def test_a_log_page_is_one_by_identifier_named_by_the_table_of_identifiers():
    """
    Base 2.4 Figure 209 names log page 24h "Manufacturer Default Configuration", and
    Figure 31 names it "... Status". Figure 31 also lists 02h once for each scope. There
    is one log page for each identifier, named by Figure 209, with the other name and
    the columns of Figure 31 added. Its structure is the figure in the section that its
    row cites whose name is the name of the log page. The structure of 12h is the figure
    there, although that figure has another name.
    """

    requirements = figure_of(
        31,
        "Log Page Support Requirements",
        ("Log Page Name", "Log Page Identifier", "I/O", "Reference"),
        ("Foo Information (Controller scope)", "02h", "M", "5.1"),
        ("Foo Information (Namespace scope)", "02h", "O", "5.1"),
        ("Bar Default Configuration Status", "24h", "O", "5.2"),
    )
    identifiers = figure_of(
        209,
        "Get Log Page - Log Page Identifiers",
        ("Log Page Identifier", "Scope", "Log Page Name", "Reference Section"),
        ("02h", "Controller", "Foo Information", "5.1"),
        ("12h", "Controller", "Baz Identifiers Supported and Effects", "5.3"),
        ("24h", "Controller", "Bar Default Configuration", "5.2"),
    )
    layouts = [
        figure_of(300, f"{name} Log Page", ("Bytes", "Description"), *rows)
        for name, rows in (
            ("Foo Information", [("00", "Foo (FOO): The foo.")]),
            ("Bar Extended Default", [("00", "Ext (EXT): The extended.")]),
            ("Bar Default Configuration Status", [("00", "Bar (BAR): The bar.")]),
            ("Baz Effects", [("00", "Baz (BAZ): The baz.")]),
        )
    ]
    for layout, number, section in zip(layouts, (301, 302, 303, 304), "1223"):
        layout.figure_nr, layout.section = number, f"5.{section}"
        layout.caption = layout.caption.replace("Figure 300", f"Figure {number}")
    spec = document_of(requirements, identifiers, *layouts)

    pages = {page.identifier: page for page in spec.log_pages.values()}
    assert len(spec.log_pages) == 3
    assert pages[0x02].name == "Foo Information"
    assert pages[0x02].columns["io"] == "M"
    assert pages[0x24].name == "Bar Default Configuration"
    assert pages[0x24].aliases == ["Bar Default Configuration Status"]
    assert pages[0x24].structure.source.figure_nr == 303
    assert pages[0x12].structure.name == "Baz Effects"


def test_two_structures_of_one_name_have_keys_by_kind_or_qualifier_or_linking_field():
    """
    Base 2.4 Figures 216 and 217 are the log page and the data structure "Commands
    Supported and Effects". NVM 1.3 Figure 190 has the caption of Figure 189 and is the
    layout of RENSCS. Base 2.4 Figures 479 and 480 are the Timestamp data structures of
    Set Features and Get Features.
    """

    spec = document_of(
        figure_of(
            216,
            "Foo Effects Log Page",
            ("Bytes", "Description"),
            ("00", "Foo (FOO): The foo."),
        ),
        figure_of(
            217,
            "Foo Effects Data Structure",
            ("Bits", "Description"),
            ("0", "Bar (BAR): The bar."),
        ),
        figure_of(
            183,
            "Reference State",
            ("Bytes", "Description"),
            ("03:00", "Reference Controller State (RCS): Refer to Figure 189."),
            ("07:04", "Reference Namespace State (RNS): Refer to Figure 190."),
        ),
        figure_of(
            189,
            "Reference Controller State",
            ("Bytes", "Description"),
            ("03:00", "Ding (DING): A ding."),
        ),
        figure_of(
            190,
            "Reference Controller State",
            ("Bytes", "Description"),
            ("03:00", "Ring (RING): A ring."),
        ),
        figure_of(
            479,
            "Foo Stamp - Data Structure for Set Features",
            ("Bytes", "Description"),
            ("05:00", "Foo Stamp (FSTAMP): The stamp."),
        ),
        figure_of(
            480,
            "Foo Stamp - Data Structure for Get Features",
            ("Bytes", "Description"),
            ("05:00", "Foo Stamp (FSTAMP): The stamp."),
        ),
    )
    names = {s.source.figure_nr: s.name for s in spec.structures}
    keys = {s.source.figure_nr: s.key for s in spec.structures}
    assert (names[479], keys[479]) == ("Foo Stamp", "foo_stamp_set_features")
    assert (names[480], keys[480]) == ("Foo Stamp", "foo_stamp_get_features")
    assert (names[216], keys[216]) == ("Foo Effects", "foo_effects")
    assert (names[217], keys[217]) == ("Foo Effects", "foo_effects_data_structure")
    assert names[189] == "Reference Controller State"
    assert names[190] == "Reference Namespace State"
    (erratum,) = [e for e in spec.errata if e.code == "caption"]
    assert erratum.source.figure_nr == 190


def test_a_numbered_field_of_another_width_and_a_size_past_a_power_of_two_are_errata():
    """
    Boot 1.4 Figure 11 gives Host Fabric Interface Descriptor 2 the bytes 64:32, 33
    bytes, between descriptors of 32 bytes. NVM 1.3 Figure 134 ends in "4096:768
    Reserved" and is 4097 bytes.
    """

    spec = document_of(
        figure_of(
            11,
            "Foo Descriptor List",
            ("Bytes", "Description"),
            ("31:00", "Foo Descriptor 1: The first."),
            ("64:32", "Foo Descriptor 2: The second."),
            ("(n*32)-1:(n-1)*32", "Foo Descriptor n: The last."),
        ),
        figure_of(
            134,
            "Foo Data Structure",
            ("Bytes", "Description"),
            ("767:00", "Foo (FOO): The foo."),
            ("4096:768", "Reserved"),
        ),
    )
    found = sorted(
        (e.source.figure_nr, e.found) for e in spec.errata if e.code == "range"
    )
    assert found == [(11, "64:32"), (134, "4096:768")]
    # The layout is the 4096 bytes the erratum names
    last = spec.structures[1].fields[-1]
    assert (last.range, last.upper, last.lower, last.width) == (
        "4096:768",
        4095,
        768,
        3328,
    )
    assert spec.structures[1].size == 4096


def test_a_range_one_bit_past_its_dwords_ends_at_their_last_bit():
    """CP 1.3 Figure 42 gives the identifier in Command Dwords 12 and 13 the bits
    "64:00"; the field is kept, at bits 63:00, and the range an erratum"""

    spec = document_of(
        figure_of(
            42,
            "Foo Load - Command Dword 12, Command Dword 13",
            ("Bits", "Description"),
            ("64:00", "Foo Identifier (FID): The identifier."),
        ),
    )
    (erratum,) = [e for e in spec.errata if e.code == "range-outside"]
    assert erratum.found == "64:00"
    (dwords,) = [d for ds in spec.dwords.values() for d in ds]
    (field,) = dwords.fields
    assert (field.acronym, field.upper, field.lower, field.width) == ("FID", 63, 0, 64)


def test_a_layout_of_another_kind_from_byte_0_has_its_gaps_reported():
    """
    SLM 1.3 Figure 13 lays out source range entries, and its second entry has no row for
    bytes 53:52. A table whose rows name the structure of each field, for example NVM
    1.3 Figure 188, cites fields of other structures and has no gaps reported.
    """

    spec = document_of(
        figure_of(
            13,
            "Foo Entries for Format 4h",
            ("Bytes", "Description"),
            ("03:00", "Foo (FOO): The foo."),
            ("07:06", "Bar (BAR): The bar."),
        ),
        figure_of(
            188,
            "Reference Foo Structures",
            ("Data Structure", "Bytes", "Description"),
            ("Foo", "03:00", "Foo (FOO): The foo."),
            ("Bar", "519:516", "Number of Bars (NB): The bars."),
        ),
    )
    (gap,) = [e for e in spec.errata if e.code == "layout-gap"]
    assert gap.source.figure_nr == 13
    kinds = {s.source.figure_nr: s.kind for s in spec.structures}
    assert kinds == {13: "other", 188: "cited_fields"}


def test_a_register_with_one_row_without_a_name_is_that_row():
    """
    CCPTR of PCIe 1.4 Figure 23 has one row, "31:00 RO 0h Shall be cleared to zero for
    NVM Express use", and no other field
    """

    spec = document_of(
        figure_of(
            23,
            "Offset 28h: FPTR - Foo Pointer",
            ("Bits", "Type", "Reset", "Description"),
            ("31:00", "RO", "0h", "Shall be cleared to zero for NVM Express use."),
        )
    )
    (register,) = spec.structures
    assert [(f.range, f.name, f.acronym) for f in register.fields] == [
        ("31:00", "Foo Pointer", "FPTR")
    ]


def test_fields_numbered_in_hexadecimal_with_rows_left_out_are_an_array():
    """
    NVM 1.3 Figure 104 lists Performance Attribute C1h, C2h, "..." and FFh Identifier.
    Base 2.4 Figure 516 lists Vendor Specific Protocol FF, F1, "..." and F0, with the
    acronyms VSPFF to VSPF0 in SPS and VSP15 to VSP0 in SSP, and gives the acronym
    AHATSDPS to two fields.
    """

    from senfd.documents.spec import Array

    spec = document_of(
        figure_of(
            104,
            "Foo Identifier List",
            ("Bytes", "Description"),
            ("15:00", "Reserved"),
            ("31:16", "Foo Attribute C1h Identifier (FAC1HI): The first."),
            ("47:32", "Foo Attribute C2h Identifier (FAC2HI): The second."),
            ("...", ""),
            ("1023:1008", "Foo Attribute FFh Identifier (FACFFHI): The last."),
        ),
        figure_of(
            516,
            "Bar Data Structure",
            ("Bits", "Description"),
            ("31", "Bar Protocol FF (BPFF): The last."),
            ("...", ""),
            ("17", "Bar Protocol F1 (BPF1): The second."),
            ("16", "Bar Protocol F0 (BPF0): The first."),
            ("15:03", "Reserved"),
            ("02", "Bar Protocol Status (BPS): The status."),
            ("01", "Bar Protocol Support (BPS): The support."),
            ("00", "Reserved"),
        ),
        figure_of(
            517,
            "Baz Data Structure",
            ("Bits", "Description"),
            ("31", "Baz Protocol FF (BZP15): The last."),
            ("...", ""),
            ("17", "Baz Protocol F1 (BZP1): The second."),
            ("16", "Baz Protocol F0 (BZP0): The first."),
            ("15:00", "Reserved"),
        ),
    )
    foo, bar, baz = spec.structures
    assert foo.fields[-1].array == Array(
        name="Foo Attribute Identifier",
        index=255,
        first=193,
        count=63,
        stride=16,
        lower=16,
    )
    assert bar.fields[0].array == Array(
        name="Bar Protocol",
        acronym="BP",
        index=255,
        first=240,
        count=16,
        stride=1,
        lower=16,
    )
    assert [f.array.index for f in baz.fields[:3]] == [255, 241, 240]
    assert sorted((e.source.figure_nr, e.code, e.found) for e in spec.errata) == [
        (516, "acronym", "BPS"),
        (517, "acronym", ""),
    ]


def test_a_layout_of_bytes_of_another_structure_extends_it():
    """
    NVM 1.3 Figure 126 lays out AWUN, AWUPF and ACWU, bytes 527:526 to 533:532 of
    Identify Controller, Base 2.4 Figure 338, which has these fields too. MI 2.2 Figure
    41 lays out bytes 07:06 of Figure 40, which the text calls "the CPSR field in the
    Control Primitive Success Response".
    """

    from senfd.documents.spec import resolve

    base = document_of(
        figure_of(
            338,
            "Foo Controller Data Structure",
            ("Bytes", "Description"),
            ("01:00", "Foo Identifier (FID)"),
            ("03:02", "Foo Write Unit (FWU)"),
            ("07:04", "Foo Atomic Unit (FAU)"),
        ),
        stem="base",
    )
    figure = figure_of(
        41,
        "Pause Foo Response Fields",
        ("Bytes", "Description"),
        ("07:06", "Pause Flags (PFL)"),
    )
    figure.mentions = [
        "The format of the FSR field in the Foo Response is shown in Figure 41."
    ]
    command_set = document_of(
        figure_of(
            126,
            "Foo Controller Data Structure",
            ("Bytes", "Description"),
            ("03:02", "Foo Write Unit (FWU): For this command set."),
            ("07:04", "Foo Atomic Unit (FAU): For this command set."),
        ),
        figure_of(
            40,
            "Foo Response Fields",
            ("Bytes", "Description"),
            ("05:00", "Reserved"),
            ("07:06", "Foo Specific Response (FSR)"),
        ),
        figure,
        stem="nvm",
    )
    command_set.structures += base.structures
    resolved = resolve(command_set)
    extends = {
        s.source.figure_nr: (s.extends and s.extends.figure_nr, s.extends_field)
        for s in resolved.structures
    }
    assert extends == {
        126: (338, None),
        40: (None, None),
        41: (40, "FSR"),
        338: (None, None),
    }


def test_a_field_has_the_encoding_and_byte_order_its_description_states():
    """
    FR of Identify Controller, Base 2.4 Figure 338, is "the currently active firmware
    revision, as an ASCII string", and FGUID "is big endian". FR of NVM 1.3 Figure 189
    has "the value of the FR field in the Identify Controller data structure".
    """

    spec = document_of(
        figure_of(
            338,
            "Identify Foo Controller Data Structure",
            ("Bytes", "Description"),
            ("07:00", "Foo Revision (FR): The revision, as an ASCII string."),
            ("23:08", "Foo Unique Identifier (FGUID): This field is big endian."),
            ("39:24", "Foo Name (FNAME): A UTF-8 null-terminated string."),
            (
                "55:40",
                "Foo Identity (FUUID): A 128-bit Universally Unique Identifier (UUID).",
            ),
            ("63:56", "Foo Count (FCNT): The count."),
        ),
        figure_of(
            189,
            "Foo Reference Data Structure",
            ("Bytes", "Description"),
            (
                "07:00",
                "Foo Revision (FR): The value of the FR field in the Identify Foo Controller data structure.",
            ),
            (
                "23:08",
                "Foo Unique Identifier (FGUID): The value of the FGUID field in the Identify Foo Controller data structure.",
            ),
        ),
    )
    found = [
        [(f.acronym, f.encoding, f.byte_order) for f in s.fields]
        for s in spec.structures
    ]
    assert found == [
        [
            ("FR", "ascii", None),
            ("FGUID", None, "big-endian"),
            ("FNAME", "utf-8", None),
            ("FUUID", "uuid", None),
            ("FCNT", None, None),
        ],
        [("FR", "ascii", None), ("FGUID", None, "big-endian")],
    ]


def test_a_short_definition_names_its_value_and_a_title_names_one_code_only():
    """
    AET of Base 2.4 lists 000b "Error status" beside 010b "Notice". NVM 1.3 gives the
    sections of CNS 00h and CNS 09h the same title, "NVM Command Set Identify Namespace
    Data Structure".
    """

    from senfd.documents.spec import name_by_sections, name_lists_of_names
    from senfd.tables import Cell, Row, Table

    values = Table(
        rows=[
            Row(cells=[Cell(text=t) for t in row])
            for row in (
                ("Value", "Definition"),
                ("000b", "Error status"),
                ("001b", "Notice"),
                ("010b", "One or more of the logical blocks are allocated."),
                ("011b to 111b", "Reserved"),
            )
        ]
    )
    described = Cell(text="Foo Event Type (FET): The type.", tables=[values])
    document = SpecDocument()
    from senfd.documents.normalized import normalize_figure
    from senfd.documents.spec import add_figure

    figure = figure_of(
        1, "Foo Data Structure", ("Bits", "Description"), ("02:00", described)
    )
    add_figure(document, normalize_figure(figure, []), "example")
    name_lists_of_names(document)
    (field,) = document.structures[0].fields
    assert [(v.value, v.name) for v in field.values] == [
        ("000b", "Error status"),
        ("001b", "Notice"),
        ("010b", None),
        ("011b to 111b", "Reserved"),
    ]

    document = SpecDocument()
    document.values.append(cns_values([("00h", "5.1", False), ("09h", "5.2", False)]))
    name_by_sections(
        document,
        {
            "5.1": "Foo Identify Namespace Data Structure (CNS 00h)",
            "5.2": "Foo Identify Namespace Data Structure (CNS 09h, CSI 00h)",
        },
    )
    assert [e.name for e in document.values[0].entries] == [
        "Foo Identify Namespace Data Structure",
        None,
    ]


def test_a_run_listed_in_full_and_groups_of_rows_named_by_index_are_arrays():
    """
    TSEN1 to TSEN8 of the SMART / Health Information log page are listed one by one. NVM
    1.3 Figure 40 names its groups of rows "Source Range 0" to "Source Range 127" in a
    column of their own; each group is an entry, whose fields lie at offsets from the
    start of the entry.
    """

    from senfd.documents.spec import Array

    spec = document_of(
        figure_of(
            213,
            "Foo Health Data Structure",
            ("Bytes", "Description"),
            ("01:00", "Foo Sensor 1 (FSEN1): The first."),
            ("03:02", "Foo Sensor 2 (FSEN2): The second."),
            ("05:04", "Foo Sensor 3 (FSEN3): The third."),
            ("07:06", "Bar Mode 1 (BM1): One."),
            ("09:08", "Bar Mode 2 (BM2): Two."),
        ),
        figure_of(
            40,
            "Foo Range Entries",
            ("Range", "Bytes", "Description"),
            ("Foo Range 0", "07:00", "Foo Start (FST): The start."),
            ("", "15:08", "Foo Length (FLEN): The length."),
            ("Foo Range 1", "23:16", "Foo Start (FST): The start."),
            ("Foo Range 1", "31:24", "Foo Length (FLEN): The length."),
            ("...", "", ""),
            ("Foo Range 3", "55:48", "Foo Start (FST): The start."),
            ("Foo Range 3", "63:56", "Foo Length (FLEN): The length."),
        ),
    )
    health, ranges = spec.structures
    assert health.fields[2].array == Array(
        name="Foo Sensor", acronym="FSEN", index=3, first=1, count=3, stride=2, lower=0
    )
    assert health.fields[3].array == Array(
        name="Bar Mode", acronym="BM", index=1, first=1, count=2, stride=2, lower=6
    )
    assert [(f.name, f.range, f.elided) for f in ranges.fields] == [
        ("Foo Range 0", "15:00", False),
        ("Foo Range 1", "31:16", False),
        ("Foo Range 3", "63:48", True),
    ]
    assert ranges.fields[2].array == Array(
        name="Foo Range", index=3, first=0, count=4, stride=16, lower=0
    )
    assert [(f.acronym, f.upper, f.lower) for f in ranges.fields[2].fields] == [
        ("FST", 7, 0),
        ("FLEN", 15, 8),
    ]


def test_a_field_of_an_entry_named_by_an_acronym_has_the_name_of_entry_0():
    """
    The rows of Source Range 1 and Source Range 127 of SLM 1.3 Figure 13 give only the
    acronyms, as SNSID, which the rows of Source Range 0 give with the names
    """

    spec = document_of(
        figure_of(
            13,
            "Foo Range Entries",
            ("Range", "Bytes", "Description"),
            ("Foo Range 0", "07:00", "Foo Start (FST): The start."),
            ("", "15:08", "Foo Length (FLEN): The length."),
            ("Foo Range 1", "23:16", "FST"),
            ("Foo Range 1", "31:24", "FLEN"),
        ),
    )
    (ranges,) = spec.structures
    assert [[(f.name, f.acronym) for f in e.fields] for e in ranges.fields] == [
        [("Foo Start", "FST"), ("Foo Length", "FLEN")],
        [("Foo Start", "FST"), ("Foo Length", "FLEN")],
    ]


def test_each_entry_of_a_run_links_the_structure_one_of_them_links():
    """
    SC Entry 0 of Base 2.4 Figure 361 is "defined in Figure 362", and SC Entry 1 cites
    nothing. Subsystem Namespace Descriptor n of Boot 1.4 Figure 16 cites Figure 9 for
    the field that counts the descriptors.
    """

    spec = document_of(
        figure_of(
            9,
            "Foo Table",
            ("Bytes", "Description"),
            ("63:00", "Number of Foo Entries (NFE): The count."),
        ),
        figure_of(
            361,
            "Foo List",
            ("Bytes", "Description"),
            ("63:00", "Foo Entry 0: The first, defined in Figure 362."),
            ("127:64", "Foo Entry 1: The second, if present."),
            (
                "(n*64)-1:(n-1)*64",
                "Foo Entry n: The last, n is NFE (refer to Figure 9).",
            ),
        ),
        figure_of(
            362,
            "Foo Entry",
            ("Bytes", "Description"),
            ("63:00", "Foo Value (FV): The value."),
        ),
    )
    (listing,) = [s for s in spec.structures if s.source.figure_nr == 361]
    assert [f.structure and f.structure.figure_nr for f in listing.fields] == [362] * 3


def test_an_entry_of_no_known_size_or_named_as_a_structure_links_that_structure():
    """
    Power Histogram Descriptor 0 of Base 2.4 Figure 305 is at "63+PHDS:64" and cites
    Figure 306, whose size is not that of the entry. The Registrant Data Structure
    entries of Base 2.4 Figure 671 cite nothing, and Figure 673 is captioned
    "Registrant".
    """

    spec = document_of(
        figure_of(
            305,
            "Foo Histogram",
            ("Bytes", "Description"),
            ("63:00", "Foo Descriptor Size (PHDS): The size."),
            ("63+PHDS:64", "Foo Descriptor 0: The first, as defined in Figure 306."),
            ("PHDS*2+63:64+PHDS", "Foo Descriptor 1: The second, if any."),
        ),
        figure_of(
            306,
            "Foo Descriptor",
            ("Bytes", "Description"),
            ("07:00", "Foo Count (FC): The count."),
        ),
        figure_of(
            671,
            "Foo Status",
            ("Bytes", "Description"),
            ("23:00", "Foo Header (FH): The header."),
            ("47:24", "Bar Data Structure 0: The first."),
            ("71:48", "Bar Data Structure 1: The second."),
        ),
        figure_of(
            673,
            "Bar",
            ("Bytes", "Description"),
            ("15:00", "Bar Identifier (BID): The identifier."),
            ("23:16", "Bar Key (BK): The key."),
        ),
    )
    figures = {s.source.figure_nr: s for s in spec.structures}
    linked = {
        nr: [f.structure and f.structure.figure_nr for f in figures[nr].fields]
        for nr in (305, 671)
    }
    assert linked == {305: [None, 306, 306], 671: [None, 673, 673]}


def test_dwords_in_a_section_titled_with_a_code_are_an_operation_selected_by_it():
    """
    MI 2.2 lays out the Management Dword 0 of Configuration Get for each configuration
    in a section of its own, for example "SMBus/I2C Frequency (Configuration Identifier
    01h)". Base 2.4 Figure 343, "Command Dword 11 - CNS Specific Identifier" in "NVM Set
    List (CNS 04h)", names a field of Identify. Figure 352 is in "Endurance Group List
    (19h)".
    """

    def placed(figure, section, title):
        figure.section, figure.section_title = section, title
        return figure

    spec = document_of(
        figure_of(
            1,
            "Opcodes for Admin Commands",
            OPCODES,
            ("00b", "00b", "10h", "Foo Get", "5.1"),
            ("00b", "10b", "11h", "Foo Identify", "5.2"),
        ),
        placed(
            figure_of(
                2,
                "Foo Get - Command Dword 10",
                ("Bits", "Description"),
                ("31:08", "Reserved"),
                ("07:00", "Configuration Identifier (CID): The configuration."),
            ),
            "5.1",
            "Foo Get command",
        ),
        placed(
            figure_of(
                3,
                "Foo Frequency - Command Dword 11",
                ("Bits", "Description"),
                ("31:00", "Frequency (FREQ): The frequency."),
            ),
            "5.1.1",
            "Foo Frequency (Configuration Identifier 01h)",
        ),
        placed(
            figure_of(
                4,
                "Foo Identify - Command Dword 11",
                ("Bits", "Description"),
                ("31:24", "Command Set Identifier (CSI): The set."),
                ("23:08", "CNS Specific Identifier (CNSSID): The identifier."),
                ("07:00", "Controller or Namespace Structure (CNS): The structure."),
            ),
            "5.2",
            "Foo Identify command",
        ),
        placed(
            figure_of(
                5,
                "Command Dword 11 - CNS Specific Identifier",
                ("Bits", "Description"),
                ("15:00", "Set Identifier (SETID): The set."),
            ),
            "5.2.1",
            "Foo Set List (CNS 04h, CSI 02h)",
        ),
        placed(
            figure_of(
                6,
                "Command Dword 11 - CNS Specific Identifier",
                ("Bits", "Description"),
                ("15:00", "Group Identifier (GID): The group."),
            ),
            "5.2.2",
            "Foo Group List (19h)",
        ),
    )
    commands = spec.command_sets["admin"].commands
    operations = {
        name: [
            (o.name, o.selectors, [d.source.figure_nr for d in o.sqe])
            for o in commands[name].operations
        ]
        for name in ("foo_get", "foo_identify")
    }
    assert operations == {
        "foo_get": [("Foo Frequency", {"CID": 1}, [3])],
        "foo_identify": [
            ("Foo Set List", {"CNS": 4, "CSI": 2}, [5]),
            ("Foo Group List", {"CNS": 0x19}, [6]),
        ],
    }
    assert spec.unassigned == {}


def test_the_parts_of_a_value_split_over_two_fields_are_parts_of_it():
    """
    NUMDL and NUMDU of Get Log Page, "Number of Dwords Lower" and "Upper", are in two
    dwords. "KV Key[63:00]" and "KV Key[127:64]" of KV 1.4 are the two parts of the key.
    """

    from senfd.documents.spec import Part

    spec = document_of(
        figure_of(
            1,
            "Opcodes for Admin Commands",
            OPCODES,
            ("00b", "10b", "02h", "Foo Get", "5.1"),
        ),
        figure_of(
            2,
            "Foo Get - Command Dword 10",
            ("Bits", "Description"),
            ("31:16", "Number of Foos Lower (NUMFL): The lower bits."),
            ("15:00", "Foo Identifier (FID): The foo."),
        ),
        figure_of(
            3,
            "Foo Get - Command Dword 11",
            ("Bits", "Description"),
            ("31:16", "Reserved"),
            ("15:00", "Number of Foos Upper (NUMFU): The upper bits."),
        ),
        figure_of(
            4,
            "Foo Data Structure",
            ("Bytes", "Description"),
            ("07:00", "Foo Key[63:00]: The key."),
            ("15:08", "Foo Key[127:64]: The key."),
        ),
    )
    fields = {
        f.acronym or f.name: f.part
        for d in spec.command_sets["admin"].commands["foo_get"].sqe
        for f in d.fields
    }
    assert fields["NUMFL"] == Part(name="Number of Foos", acronym="NUMF", shift=0)
    assert fields["NUMFU"] == Part(name="Number of Foos", acronym="NUMF", shift=16)
    assert fields["FID"] is None
    (key,) = spec.structures
    assert [f.part for f in key.fields] == [
        Part(name="Foo Key", shift=0),
        Part(name="Foo Key", shift=64),
    ]


@pytest.mark.parametrize(
    "condition, expected",
    [
        ("CETYPE is cleared to 0h", ("CETYPE", "==", 0)),
        ("CETYPE is non-zero", ("CETYPE", "!=", 0)),
        ("FMOD is set to 10b", ("FMOD", "==", 2)),
        ("Foo Mode is set", None),
        (None, None),
    ],
)
def test_the_condition_of_dwords_is_a_comparison_where_it_states_one(
    condition, expected
):
    """NVM 1.3 lays out dwords of Copy where "CETYPE is cleared to 0h" and
    where "CETYPE is non-zero" """

    from senfd.documents.spec import comparison_of

    found = comparison_of(condition)
    assert (found and (found.field, found.comparison, found.value)) == expected


def test_a_field_is_not_linked_to_a_structure_whose_only_field_it_is():
    """
    ESUBNQN of Base 2.4 Figure 385 cites Figure 381, whose only field is ESUBNQN at the
    same bytes
    """

    spec = document_of(
        figure_of(
            381,
            "Foo Name Data Structure",
            ("Bytes", "Description"),
            ("255:00", "Foo Name (FNAME): The name."),
        ),
        figure_of(
            385,
            "Foo Descriptor Data Structure",
            ("Bytes", "Description"),
            ("255:00", "Foo Name (FNAME): The name (refer to Figure 381)."),
            ("257:256", "Reserved"),
        ),
    )
    descriptor = [s for s in spec.structures if s.source.figure_nr == 385][0]
    assert descriptor.fields[0].structure is None


def test_the_dwords_of_an_operation_within_one_field_refine_that_field():
    """
    FDPET, bit 08 of the FDP Events of Base 2.4 Figure 301, lies within LSP, bits 14:08
    of Get Log Page Command Dword 10. Dwords that lay out fields within two fields, or
    the whole dword, refine no field.
    """

    from senfd.documents.spec import Bits, Dwords, Source, refined_by

    def bits(text, acronym=None):
        upper, lower = (int(n) for n in (text.split(":") * 2)[:2])
        return Bits(
            unit="bits",
            upper=upper,
            lower=lower,
            range=text,
            acronym=acronym,
            name=acronym or "Reserved",
            role="field",
            kind="span",
            width=upper - lower + 1,
        )

    def dwords(*fields):
        source = Source(document="Base", figure_nr=1)
        return Dwords(lower=10, upper=10, fields=list(fields), source=source)

    command = [
        dwords(bits("31:16", "NUMDL"), bits("14:08", "LSP"), bits("07:00", "LID"))
    ]
    assert refined_by(command, dwords(bits("14:09"), bits("08", "FDPET"))) == "LSP"
    assert refined_by(command, dwords(bits("15:08", "FOO"))) is None
    assert refined_by(command, dwords(bits("31:00", "BAR"))) is None


def test_short_definitions_beside_names_acronyms_and_asides_are_tidied():
    """
    MO 00h "No action" of Base 2.4 Figure 651 is a name, because "Reclaim Unit Handle
    Status" names another value of the list. SHST 00b keeps "no shutdown has been
    requested" as its description, and "(Controller scope)" stays in the name. ORI 1
    "Get Active ZoneGroup (GAZ) operation" has the acronym GAZ. PIT 001b of CP 1.2
    Figure 27 has the acronym PUID from its Acronym column. The version of "RoCE (v1)"
    of RDMA 1.3 Figure 3 is part of the name.
    """

    from senfd.documents.spec import Entry, Source, Values, tidy_value_names

    def values_of(*entries):
        return Values(
            kind="other",
            name="Foo",
            columns=[],
            entries=list(entries),
            source=Source(document="Base", figure_nr=1),
        )

    document = SpecDocument()
    document.values = [
        values_of(
            Entry(value="00h", description="No action"),
            Entry(value="01h", name="Foo Status", description="Reports foo."),
            Entry(value="02h", description="Foo is set and bar is cleared after it."),
            Entry(value="03h", description="Refer to: the foo."),
        ),
        values_of(
            Entry(
                value="00b", name="Normal operation (no shutdown has been requested)"
            ),
            Entry(value="01b", name="Foo Information (Controller scope)"),
            Entry(value="10b", name="Get Active FooGroup (GAF) operation"),
            Entry(
                value="11b", name="Foo Unique Identifier", columns={"acronym": "FUID"}
            ),
            Entry(value="100b", name="FooCE (v1)"),
        ),
        values_of(
            Entry(value="0h", description="No action"),
            Entry(value="1h", description="Vendor specific"),
        ),
    ]
    tidy_value_names(document)

    assert [(e.name, e.description) for e in document.values[0].entries] == [
        ("No action", ""),
        ("Foo Status", "Reports foo."),
        (None, "Foo is set and bar is cleared after it."),
        (None, "Refer to: the foo."),
    ]
    assert [(e.acronym, e.name, e.description) for e in document.values[1].entries] == [
        (None, "Normal operation", "no shutdown has been requested"),
        (None, "Foo Information (Controller scope)", ""),
        ("GAF", "Get Active FooGroup operation", ""),
        ("FUID", "Foo Unique Identifier", ""),
        (None, "FooCE (v1)", ""),
    ]
    # Without a named value in the list, definitions stay descriptions.
    assert [e.name for e in document.values[2].entries] == [None, None]

    # A named range of reserved values counts as a named value, for example in PRS of
    # Base 2.4 Figure 641. The initials of a name may skip words, for example AAZ of ORI
    # 2 of Figure 330. The values of a case are tidied too, for example ZRAS 0h of ZNS
    # 1.4 Figure 35.
    from senfd.documents.spec import Bits, Case, Structure

    case = Case(
        selector="FA",
        values=[
            Entry(value="0h", description="List all foos."),
            Entry(value="1h", name="Reserved"),
        ],
    )
    document = SpecDocument()
    document.values = [
        values_of(
            Entry(value="000b", description="4 bytes"),
            Entry(value="010b to 111b", name="Reserved"),
            Entry(
                value="001b", description="Add or Replace Active Foo (AAF) operation"
            ),
        )
    ]
    document.structures = [
        Structure(
            name="Foo",
            kind="data_structure",
            unit="bits",
            fields=[
                Bits(
                    name="Foo Action Specific",
                    acronym="FAS",
                    unit="bits",
                    role="field",
                    kind="span",
                    range="7:4",
                    upper=7,
                    lower=4,
                    width=4,
                    cases=[case],
                )
            ],
            source=Source(document="ZNS", figure_nr=35),
        )
    ]
    tidy_value_names(document)
    assert [(e.acronym, e.name) for e in document.values[0].entries] == [
        (None, "4 bytes"),
        (None, "Reserved"),
        ("AAF", "Add or Replace Active Foo operation"),
    ]
    assert case.values[0].name == "List all foos"


def test_entries_at_a_text_alternating_or_before_a_named_last_are_arrays():
    """
    Media Unit Status Descriptor 0 and 1 of Base 2.4 Figure 263 are at "NOTE 1". Entry 0
    and Entry N of Figure 322 are an array. Zone Descriptor and Zone Descriptor
    Extension of ZNS 1.5 Figure 37 alternate, and each pair is an entry of an array whose
    fields lie at offsets from the start of the entry. CDW14 and CDW15 at
    "n/a" of MI 2.2 Figure 49 are not an array, and neither are ED and PAD. Exported NVM
    Subsystem Descriptor 1 and 2 of Base 2.4 Figure 384 are 520 and 22 bytes, where the
    formula of Descriptor N gives 260. The descriptors are an array with that stride,
    and the two are candidate errata.
    """

    def arrays(*rows):
        figure = figure_of(1, "Foo List", ("Bytes", "Description"), *rows)
        document = document_of(figure)
        (structure,) = document.structures
        fields = [
            (f.name, f.array and (f.array.name, f.array.index, f.array.stride))
            for f in structure.fields
        ]
        return fields, [e.message for e in document.errata if e.code == "range"]

    assert arrays(
        ("NOTE 1", "Foo Descriptor 0: The first."),
        ("NOTE 1", "Foo Descriptor 1: The second."),
        ("NOTE 1", "Foo Descriptor NFD-1: The last."),
    )[0] == [
        ("Foo Descriptor 0", ("Foo Descriptor", 0, None)),
        ("Foo Descriptor 1", ("Foo Descriptor", 1, None)),
        ("Foo Descriptor NFD-1", ("Foo Descriptor", None, None)),
    ]
    assert arrays(
        ("07:00", "Foo Count (FC): The count."),
        ("(TEL - 1) + 1024: 1024", "Entry 0: The first."),
        ("TFL - 1: TFL - TEL", "Entry N: The last."),
    )[0][1:] == [("Entry 0", ("Entry", 0, None)), ("Entry N", ("Entry", None, None))]
    assert arrays(
        ("07:00", "Number of Foos (NF): The count."),
        ("63:08", "Foo Descriptor 0: The first."),
        ("(FDES+63):64", "Foo Descriptor Extension 0: The first."),
        ("(FDES+127):(FDES+64)", "Foo Descriptor 1: The second."),
        ("((2*FDES)+127):(FDES+128)", "Foo Descriptor Extension 1: The second."),
    )[0][1:] == [
        (
            "Foo Descriptor and Foo Descriptor Extension 0",
            ("Foo Descriptor and Foo Descriptor Extension", 0, None),
        ),
        (
            "Foo Descriptor and Foo Descriptor Extension 1",
            ("Foo Descriptor and Foo Descriptor Extension", 1, None),
        ),
    ]
    paired = document_of(
        figure_of(
            1,
            "Foo List",
            ("Bytes", "Description"),
            ("07:00", "Number of Foos (NF): The count."),
            ("63:08", "Foo Descriptor 0: The first."),
            ("(FDES+63):64", "Foo Descriptor Extension 0: The first."),
            ("(FDES+127):(FDES+64)", "Foo Descriptor 1: The second."),
            ("((2*FDES)+127):(FDES+128)", "Foo Descriptor Extension 1: The second."),
        )
    ).structures[0]
    assert [
        (f.range, [(g.name, g.range) for g in f.fields]) for f in paired.fields[1:]
    ] == [
        (
            "FDES + 63:8",
            [
                ("Foo Descriptor 0", "55:00"),
                ("Foo Descriptor Extension 0", "FDES + 55:56"),
            ],
        ),
        (
            "2*FDES + 127:FDES + 64",
            [
                ("Foo Descriptor 1", "63:00"),
                ("Foo Descriptor Extension 1", "FDES + 63:64"),
            ],
        ),
    ]
    assert arrays(
        ("n/a", "Foo Dword 14 (FDW14): The first."),
        ("n/a", "Foo Dword 15 (FDW15): The second."),
    )[0] == [("Foo Dword 14", None), ("Foo Dword 15", None)]
    assert arrays(
        ("15:00", "Foo Header (FH): The header."),
        ("FL-1+16:16", "Eye Data (ED): The data."),
        ("(DS-1):FL+16", "Padding (PAD): The rest."),
    )[0][1:] == [("Eye Data", None), ("Padding", None)]
    fields, errata = arrays(
        ("3:0", "Foo Count (FC): The count."),
        ("523:4", "Foo Descriptor 1: The first."),
        ("285:264", "Foo Descriptor 2: The second."),
        ("…", "…"),
        ("((N * 260) + 3): ((N-1) * 260) + 4", "Foo Descriptor N: The last."),
    )
    assert [a and a[2] for _, a in fields] == [None, 260, 260, 260]
    assert errata == [
        f"Field {r} Foo Descriptor {i}: {w} bytes where the formula of the last "
        "field numbered so gives 260"
        for r, i, w in (("523:4", 1, 520), ("285:264", 2, 22))
    ]


def test_bytes_of_a_field_are_encoded_as_that_field():
    """
    NQNID of Base 2.4 Figure 698 holds bytes 223:4 of SUBNQN of Figure 338, and is UTF-8
    as SUBNQN is
    """

    document = document_of(
        figure_of(
            338,
            "Foo Controller Data Structure",
            ("Bytes", "Description"),
            ("255:00", "Foo NQN (FOONQN): The NQN as a UTF-8 null-terminated string."),
        ),
        figure_of(
            698,
            "Foo Unique String",
            ("Bytes", "Description"),
            (
                "219:000",
                "Foo Substring (FOOID): This field shall contain bytes 223:4 of the "
                "Foo NQN (FOONQN) field (refer to Figure 338 ).",
            ),
        ),
    )
    (field,) = next(s for s in document.structures if s.source.figure_nr == 698).fields
    assert (field.encoding, field.encoding_from.figure_nr) == ("utf-8", 338)


def test_an_encoding_and_a_byte_order_are_taken_where_the_text_states_them():
    """
    The paragraph that refers to Base 2.4 Figure 215 says "The firmware revision is
    indicated as an ASCII string". Every NQN is UTF-8, as SUBNQN of Figure 338 says.
    NGUID of KV 1.4 Figure 42 refers to another document, whose NGUID is big-endian. A
    field of one byte has no byte order, even where the description states one for its
    dword.
    """

    from senfd.documents.spec import merge

    slots = figure_of(
        215,
        "Foo Slot Information Log Page",
        ("Bytes", "Description"),
        ("07:00", "Foo Revision for Slot 1 (FRS1): The revision in slot 1."),
    )
    slots.mentions = ["The foo revision is indicated as an ASCII string."]
    base = document_of(
        slots,
        figure_of(
            338,
            "Foo Controller Data Structure",
            ("Bytes", "Description"),
            ("255:00", "Foo NQN (FOONQN): The NQN as a UTF-8 null-terminated string."),
            ("271:256", "Foo GUID (FGUID): The GUID. This field is big endian."),
            (
                "272",
                "Foo Opcode (FOPC): The byte ordering of the dword is little endian.",
            ),
        ),
        figure_of(
            328,
            "Bar Entry Data Structure",
            ("Bytes", "Description"),
            ("255:00", "Bar NQN (BARNQN): The NQN, a null-terminated string."),
        ),
        stem="Base",
    )
    kv = document_of(
        figure_of(
            42,
            "Bar Namespace Data Structure",
            ("Bytes", "Description"),
            ("15:00", "Foo GUID (FGUID): Refer to the Base specification."),
        ),
        stem="KV",
    )
    spec = merge([base, kv])
    fields = {
        (s.source.document, f.acronym): f for s in spec.structures for f in s.fields
    }
    assert fields[("Base", "FRS1")].encoding == "ascii"
    nqn = fields[("Base", "BARNQN")]
    assert (nqn.encoding, nqn.encoding_from.figure_nr) == ("utf-8", 338)
    assert fields[("Base", "FOONQN")].encoding_from is None
    guid = fields[("KV", "FGUID")]
    assert (guid.byte_order, guid.byte_order_from.document) == ("big-endian", "Base")
    assert fields[("Base", "FGUID")].byte_order_from is None
    assert fields[("Base", "FOPC")].byte_order is None


def test_a_log_page_has_the_source_of_the_document_that_lays_it_out():
    """
    MI 2.2 Figure 144 and SLM 1.3 Figure 5 list log page 85h, no table of log page
    identifiers does, and SLM 1.3 lays the log page out. The log page has the source,
    the columns and the footnotes of SLM 1.3, and the columns that only MI 2.2 has. A
    log page of a table of identifiers keeps the source of that table.
    """

    from senfd.documents.spec import merge

    summary = document_of(
        figure_of(
            144,
            "Management Endpoint - Log Page Support",
            ("Log Page Name", "Log Page Identifier", "I/O", "NVMe Enclosure"),
            ("Foo Namespaces", "85h", "Refer to the Foo Specification", "O"),
            ("Bar List", "86h", "Refer to the Foo Specification", "O"),
        ),
        stem="A Management Specification",
    )
    support = figure_of(
        5,
        "Foo Log Page Support",
        ("Log Page Name", "Log Page Identifier", "I/O", "Reference"),
        ("Foo Namespaces", "85h", "M", "4.1"),
        ("Bar List", "86h", "P", "4.2"),
    )
    identifiers = figure_of(
        25,
        "Get Log Page - Log Page Identifiers",
        ("Log Page Identifier", "Scope", "Log Page Name", "Reference Section"),
        ("86h", "Controller", "Bar List", "4.2"),
    )
    layout = figure_of(
        26,
        "Foo Namespaces Log Page",
        ("Bytes", "Description"),
        ("00", "Foo (FOO): The foo."),
    )
    layout.section = "4.1"
    defining = document_of(support, identifiers, layout, stem="Foo Specification")

    pages = {p.identifier: p for p in merge([summary, defining]).log_pages.values()}
    foo, bar = pages[0x85], pages[0x86]
    assert (foo.source.document, foo.source.figure_nr) == ("Foo Specification", 5)
    assert foo.columns == {"io": "M", "reference": "4.1", "nvme_enclosure": "O"}
    assert foo.structure.source.figure_nr == 26
    assert (bar.source.document, bar.source.figure_nr) == ("Foo Specification", 25)


def test_a_value_is_named_by_its_definition_column_or_sentence_and_the_name_tidied():
    """
    AET 000b of Base 2.4 refers to Figure 153, not to a section, and is named "Error
    status". CNS 09h, whose section NVM 1.3 titles as the section of 00h, is named for
    what its definition is for. "CAP: Controller Capabilities" has an acronym. An aside
    and the text after a colon move to the description. SEL 01h is named by its
    Management Operation column, and AL 11b by its first sentence.
    """

    from senfd.documents.spec import (
        Entry,
        Source,
        Values,
        name_by_documents,
        name_lists_of_names,
        tidy_value_names,
        value_names,
    )

    def values_of(*entries):
        return Values(
            kind="other",
            name="Foo",
            columns=[],
            entries=list(entries),
            source=Source(document="Base", figure_nr=1),
        )

    document = SpecDocument()
    document.values = [
        values_of(
            Entry(
                value="000b",
                description="Error status",
                columns={"reference": "Figure 153"},
            ),
            Entry(
                value="001b", description="Foo status", columns={"reference": "5.1.2"}
            ),
            Entry(value="010b", name="Notice"),
        ),
        values_of(
            Entry(value="0h", name="CAP: Controller Capabilities"),
            Entry(value="1h", name="HMAC SHA-256 (refer to RFC 6234)"),
            Entry(value="2h", name="Transport Specific: Refer to Figure 34."),
            Entry(value="3h", name="Not required (i.e., not supported)"),
        ),
        values_of(
            Entry(value="01h", columns={"management_operation": "Delete"}),
            Entry(value="02h", columns={"scope": "Controller"}),
            Entry(value="11b", description="Low. Smallest possible latency."),
            Entry(value="00b", description="Foo is on. It is."),
            Entry(value="01b", description="Foo is on. It is not."),
        ),
    ]
    name_lists_of_names(document)
    assert [e.name for e in document.values[0].entries] == [
        "Error status",
        None,
        "Notice",
    ]
    name_lists_of_names(document, after_sections=True)
    assert document.values[0].entries[1].name == "Foo status"
    tidy_value_names(document)
    assert [(e.acronym, e.name, e.description) for e in document.values[1].entries] == [
        ("CAP", "Controller Capabilities", ""),
        (None, "HMAC SHA-256", "Refer to RFC 6234"),
        (None, "Transport Specific", "Refer to Figure 34."),
        (None, "Not required", "i.e., not supported"),
    ]
    entries = document.values[2].entries
    assert [e.name for e in entries] == ["Delete", None, "Low", None, None]
    assert entries[2].description == "Smallest possible latency."
    assert value_names(entries[1]) == ["Controller"]
    # A column that lists other codes names no value, for example LBARS 000b of NVM 1.3
    # Figure 140 and SGLDST 0h of Base 2.4 Figure 118.
    listing = Entry(value="000b", columns={"used_with": "10h and 11h"})
    assert value_names(listing) == []
    listing.columns["sub_type"] = "Address: The Address field specifies it."
    assert value_names(listing) == ["Address"]
    # After a code, or "All other values", a sentence names no value.
    for codes in ("1h", "All other values"):
        sentence = Entry(
            value="0h",
            columns={"types": codes, "sub_type": "For Type 1h, it is cleared."},
        )
        assert value_names(sentence) == []
    # A cell is tidied as a name is, for example CPS 10b and 11b of Base 2.4 Figure 36,
    # ACODE 00b of Figure 647, CTemp of MI 2.2 Figure 199 and NVMe/TCP of Boot 1.4
    # Figure 8. A sentence, for example of CTRLID 02h of MI 2.2 Figure 112, names no
    # value.
    cells = [
        "Domain scope (i.e., it supports domains (refer to section 3.2.5).",
        "NVM subsystem scope.",
        "Single Foo Cancel: The host requests that the foo stops.",
        "Composite Foo (CFoo): This field indicates the foo.",
        "Foo Area (Optional)",
        "NVMe/Foo (802.3 + TCP/IP)",
        "03h + (2 * (4 << CAP.DSTRD))",
        "This field contains the Foo Identifier used to return a list.",
    ]
    assert [
        value_names(Entry(value="10b", columns={"scope": cell})) for cell in cells
    ] == [
        ["Domain scope"],
        ["NVM subsystem scope"],
        ["Single Foo Cancel"],
        ["Composite Foo"],
        ["Foo Area (Optional)"],
        ["NVMe/Foo"],
        ["03h + (2 * (4 << CAP.DSTRD))"],
        [],
    ]

    nvm = "NVM Express Foo Command Set Specification, Revision 1-3"
    merged = SpecDocument()
    merged.values = [
        cns_values([("01h", "5.1", False), ("00h", nvm, False), ("09h", nvm, False)]),
    ]
    _, zero, nine = merged.values[0].entries
    zero.description = "Identify Namespace data structure for the specified NSID."
    nine.description = (
        "Identify Namespace data structure for the specified Format Index."
    )
    merged.sections = {
        "Base": {"5.1": SECTIONS["5.1"]},
        nvm: {
            "4.1": "Foo Identify Namespace Data Structure (CNS 00h)",
            "4.2": "Foo Identify Namespace Data Structure (CNS 09h, CSI 00h)",
        },
    }
    name_by_documents(merged)
    assert [zero.name, nine.name] == [
        "Foo Identify Namespace Data Structure",
        "Foo Identify Namespace Data Structure for the specified Format Index",
    ]


def test_a_field_is_linked_to_the_layout_of_its_bits_in_the_section_it_cites():
    """STATUS of Base 2.4 Figure 99, bits 31:17, refers to section 4.2.3,
    whose Figure 101 lays out the Status Field at bits 31:17 of the dword"""

    dword = figure_of(
        99,
        "Foo Entry: DW 3",
        ("Bits", "Description"),
        ("31:17", "Status (STATUS): The status. Refer to section 4.2.3."),
        ("16:00", "Foo Identifier (FID): The identifier."),
    )
    status = figure_of(
        101,
        "Foo Entry: Status Field",
        ("Bits", "Description"),
        ("31", "Do Not Retry (DNR): Do not."),
        ("30:17", "Status Code (SC): The code."),
    )
    dword.section, status.section = "4.2.1", "4.2.3"
    spec = document_of(dword, status)
    fields = {f.acronym: f for s in spec.structures for f in s.fields}
    assert fields["STATUS"].structure.figure_nr == 101
    assert fields["FID"].structure is None


def test_a_value_is_named_by_what_its_definition_says_is_used():
    """
    DESFMT 4h of SLM 1.3 Figure 11 is defined as "Source Range Entries Copy Descriptor
    Format 4h is used. Refer to Figure 12 ...", and that of NVM 1.3 Figure 35 has the
    reference in a parenthesis. A sentence about "This field" names no value, and
    neither does a name that two values have.
    """

    from senfd.documents.spec import Entry, Source, Values, tidy_value_names

    document = SpecDocument()
    document.values = [
        Values(
            kind="other",
            name="Foo",
            columns=[],
            entries=[Entry(value=f"{n}h", description=d) for n, d in enumerate(texts)],
            source=Source(document="Foo", figure_nr=11),
        )
        for texts in (
            [
                "Foo Format 0h is used (refer to Figure 40).",
                "Foo Format 1h is used. Refer to Figure 12 for the format.",
                "Foo Format 2h is used.",
                "This field is used. Refer to Figure 13 for the format.",
            ],
            ["The Foo is used.", "Foo Format is used.", "Foo Format is used. Twice."],
        )
    ]
    tidy_value_names(document)
    named, unnamed = (values.entries for values in document.values)
    assert [(e.name, e.description) for e in named] == [
        ("Foo Format 0h", "Refer to Figure 40"),
        ("Foo Format 1h", "Refer to Figure 12 for the format."),
        ("Foo Format 2h", ""),
        (None, "This field is used. Refer to Figure 13 for the format."),
    ]
    assert [e.name for e in unnamed] == [None, None, None]


def test_an_operation_is_of_a_feature_or_selected_by_a_column_and_named_by_its_csi():
    """
    Base 2.4 lays out the dwords of the Lockdown Persistence Personality, "(Personality
    Identifier 02h)", below Configurable Device Personality, whose PERID selects it.
    "(Management Operation 05h)" is selected by SEL, whose values a Management Operation
    column names. The Identify operation for CSI 01h is of the Key Value command set.
    Figure 618 calls the command whose dwords it lays out a data structure.
    """

    from senfd.documents.spec import (
        Bits,
        Command,
        CommandSet,
        Dwords,
        Entry,
        Feature,
        Operation,
        Source,
        link_titled_operations,
        name_by_identifiers,
        resolve,
    )

    def dwords(lower, section, title, *fields, figure_nr=1):
        return Dwords(
            lower=lower,
            upper=lower,
            fields=[
                Bits(
                    name=name,
                    acronym=acronym,
                    range="07:00",
                    lower=0,
                    upper=7,
                    width=8,
                    unit="bits",
                    role="field",
                    kind="span",
                    values=values,
                )
                for name, acronym, values in fields
            ],
            source=Source(
                document="Base",
                figure_nr=figure_nr,
                section=section,
                section_title=title,
            ),
        )

    document = SpecDocument()
    document.features["foo"] = Feature(
        identifier=0x22,
        name="Foo Personality",
        sqe=[
            dwords(
                13, "5.1", "Foo Personality", ("Personality Identifier", "PERID", [])
            )
        ],
        source=Source(document="Base", figure_nr=2),
    )
    selecting = [Entry(value="05h", columns={"management_operation": "Get Foo"})]
    document.command_sets["admin"] = CommandSet(
        name="Admin",
        kind="admin",
        commands={
            "bar": Command(
                name="Bar",
                opcode=0x42,
                sqe=[dwords(10, "5.2", "Bar command", ("Select", "SEL", selecting))],
                source=Source(document="Base", figure_nr=3),
            )
        },
    )
    document.dwords = {
        "lockdown": [
            dwords(
                11,
                "5.1.4",
                "Lockdown (Personality Identifier 02h)",
                ("Lock", "LCK", []),
            )
        ],
        "cqe:get_foo_state": [
            dwords(
                0,
                "5.2.1.6",
                "Get Foo State (Management Operation 05h)",
                ("Index", "IDX", []),
            )
        ],
    }
    link_titled_operations(document, set())
    (lockdown,) = document.features["foo"].operations
    assert (lockdown.name, lockdown.selectors) == ("Lockdown", {"PERID": 2})
    (getting,) = document.command_sets["admin"].commands["bar"].operations
    assert (getting.name, getting.selectors, getting.cqe[0].lower) == (
        "Get Foo State",
        {"SEL": 5},
        0,
    )

    document.command_sets["key_value"] = CommandSet(
        name="Key Value", kind="io", identifier=1
    )
    document.command_sets["admin"].commands["bar"].operations = [
        Operation(
            name="Foo Namespace",
            selectors={"CNS": 10, "CSI": 1},
            source=Source(document="KV", figure_nr=4),
        ),
        Operation(
            name="Key Value Foo",
            selectors={"CNS": 11, "CSI": 1},
            source=Source(document="KV", figure_nr=5),
        ),
    ]
    name_by_identifiers(document)
    assert [
        o.name for o in document.command_sets["admin"].commands["bar"].operations
    ] == [
        "Foo Namespace (Key Value)",
        "Key Value Foo",
    ]

    document = SpecDocument()
    document.command_sets["admin"] = CommandSet(
        name="Admin",
        commands={
            "manage_baz": Command(
                name="Manage Baz",
                opcode=0x53,
                source=Source(document="Base", figure_nr=6),
            )
        },
    )
    document.dwords = {
        "manage_baz_data_structure": [
            dwords(
                10, "5.4.6", "Manage Baz command", ("Select", "SEL", []), figure_nr=618
            )
        ]
    }
    document = resolve(document)
    command = document.command_sets["admin"].commands["manage_baz"]
    assert [d.lower for d in command.sqe] == [10]
    (erratum,) = [e for e in document.errata if e.code == "caption"]
    assert (erratum.source.figure_nr, erratum.found) == (
        618,
        "Manage Baz Data Structure",
    )


def test_runs_of_two_of_another_width_and_at_offsets_the_data_gives_are_arrays():
    """
    TMT1TC and TMT2TC of Base 2.4 Figure 213 are an array of 2. A run of two is not an
    array where the figure leaves out a row, for example the reversed last entry of
    Figure 404. SC Entry NUMENT-1 of Figure 361 closes a parenthesis that it never
    opened, and NUMENT says "up to 127 entries". Host Fabric Interface Descriptor 2 of
    Boot 1.4 Figure 11 is 33 bytes beside entries of 32 bytes. The ANA Group Descriptors
    of Figure 230 lie where the data says.
    """

    def arrays(*rows, mentions=()):
        figure = figure_of(1, "Foo List", ("Bytes", "Description"), *rows)
        (structure,) = document_of(figure).structures
        return [
            (
                f.name,
                f.array
                and (f.array.index, f.array.count, f.array.stride, f.array.maximum),
            )
            for f in structure.fields
        ]

    assert arrays(
        ("03:00", "Foo 1 Count (F1C): The count."),
        ("07:04", "Foo 2 Count (F2C): The count."),
    ) == [("Foo 1 Count", (1, 2, 4, None)), ("Foo 2 Count", (2, 2, 4, None))]
    assert arrays(
        ("03:00", "Foo Descriptor 0: The first."),
        ("07:04", "Foo Descriptor 1: The second."),
        ("4*(N+1)+3: 4*(N+4)", "Foo Descriptor N: The last."),
    ) == [("Foo Descriptor 0", None), ("Foo Descriptor 1", None)]
    assert arrays(
        ("00", "Number of Entries (NUMENT): There are up to 127 entries in the list."),
        ("31:01", "Reserved"),
        ("63:32", "Foo Entry 0: The first."),
        ("95:64", "Foo Entry 1: The second."),
        ("…", "…"),
        ("(NUMENT-1)*32+63): ((NUMENT-1)*32+32)", "Foo Entry NUMENT-1: The last."),
    )[2:] == [
        ("Foo Entry 0", (0, None, 32, 127)),
        ("Foo Entry 1", (1, None, 32, 127)),
        ("Foo Entry NUMENT-1", (None, None, 32, 127)),
    ]
    assert arrays(
        ("31:00", "Foo Descriptor 1: The first."),
        ("64:32", "Foo Descriptor 2: The second."),
        ("…", "…"),
        ("(n*32)-1:(n-1)*32", "Foo Descriptor n: The last."),
    ) == [
        ("Foo Descriptor 1", (1, None, 32, None)),
        ("Foo Descriptor 2", (2, None, 32, None)),
        ("Foo Descriptor n", (None, None, 32, None)),
    ]
    assert arrays(
        ("07:00", "Header (HDR): The header."),
        ("n:16", "Foo Group Descriptor 0: The first."),
        ("m:n+1", "Foo Group Descriptor 1: The second."),
        ("x:y", "Foo Group Descriptor NFGD-1: The last."),
    )[1:] == [
        ("Foo Group Descriptor 0", (0, None, None, None)),
        ("Foo Group Descriptor 1", (1, None, None, None)),
        ("Foo Group Descriptor NFGD-1", (None, None, None, None)),
    ]


def test_a_document_has_the_key_and_the_revision_of_its_specification(tmp_path):
    """xNVMe names its headers by the specification without the revision, as "nvm"
    for "NVM Express NVM Command Set Specification, Revision 1-3", and cites it by
    its name and revision, as "NVM Command Set 1.3" """

    from senfd.documents.normalized import NormalizedFigureDocument
    from senfd.documents.spec import FromNormalizedDocument, document_key

    stem = (
        "NVM Express Zoned Namespace Command Set Specification, Revision 1-5 Ratified"
    )
    path = tmp_path / f"{stem}{NormalizedFigureDocument.SUFFIX_JSON}"
    path.write_text(NormalizedFigureDocument().model_dump_json(), encoding="utf-8")
    document, _ = FromNormalizedDocument.convert(path, Namespace())

    assert (document.meta.key, document.meta.revision) == ("zns", "1.5")
    assert document.meta.name == "Zoned Namespace Command Set"
    assert document.documents[stem].key == "zns"
    assert document_key("NVM Express Foo Bar Specification, Revision 2-0") == "foo_bar"
    assert document_key("example") is None


def test_every_code_of_a_table_is_typed_and_every_entry_has_its_role():
    """Base 2.4 Figure 102 gives the status code types "0h" and "4h to 6h" in a column
    of no known kind; a row named "Reserved" holds a place. A table can list codes, as
    "02h and 03h", count in decimal, as "1 to 191", and end in "All others"."""

    spec = document_of(
        figure_of(
            102,
            "Foo Code Types",
            ("Value", "Description"),
            ("0h", "Ding: A foo that dings."),
            ("1h, 2h, and 3h", "Ring: A foo that rings."),
            ("4h to 6h", "Reserved"),
            ("7", "Vendor Specific"),
            ("8 to 191", "Sing: A foo that sings."),
            ("All others", "Reserved"),
            ("Version 1.0", "Bing: A foo of the first version."),
        ),
    )
    (values,) = spec.values
    typed = [e.typed.get(e.value_column) for e in values.entries]
    assert [(t.kind, t.lower, t.upper, t.listed) for t in typed[:6] if t] == [
        ("identifier", 0, 0, []),
        ("identifiers", None, None, [1, 2, 3]),
        ("identifier", 4, 6, []),
        ("number", 7, 7, []),
        ("number", 8, 191, []),
        ("others", None, None, []),
    ]
    assert typed[6] is None
    assert [e.role for e in values.entries] == [
        "field",
        "field",
        "reserved",
        "vendor_specific",
        "field",
        "reserved",
        "field",
    ]
    assert [e for e in spec.errata if e.code == "value"] == []


def test_a_value_of_a_field_named_reserved_has_the_role_reserved():
    spec = document_of(
        figure_of(
            7,
            "Foo Settings",
            ("Bytes", "Description"),
            (
                "00",
                holding(
                    "Foo Mode (FM): The mode.",
                    table_of(
                        ("Value", "Definition"),
                        ("0h", "Ding"),
                        ("1h to Fh", "Reserved"),
                    ),
                ),
            ),
        ),
    )
    (field,) = spec.structures[0].fields
    assert [(v.value, v.role) for v in field.values] == [
        ("0h", "field"),
        ("1h to Fh", "reserved"),
    ]


def test_a_value_another_column_names_reserved_has_the_role_reserved():
    """As SZU of Base 2.4, Figure 48, which writes "Reserved" in the column
    "Granularity", the form factors of MI 2.2, Figure 183, and 0h of CNTRLTYPE
    of Base 2.4 Figure 338, "Reserved (controller type not reported)" """

    spec = document_of(
        figure_of(
            7,
            "Foo Settings",
            ("Bytes", "Description"),
            (
                "00",
                holding(
                    "Foo Unit (FU): The unit.",
                    table_of(
                        ("Value", "Granularity", "Kind"),
                        ("0h", "4 KiB", "Ding"),
                        ("1h to Eh", "Reserved", ""),
                        ("Fh", "Vendor Specific", "Vendor Specific"),
                        ("10h", "Reserved", "Ding"),
                        ("11h", "Reserved (foo not reported)", ""),
                    ),
                ),
            ),
        ),
    )
    (field,) = spec.structures[0].fields
    assert [(v.value, v.role) for v in field.values] == [
        ("0h", "field"),
        ("1h to Eh", "reserved"),
        ("Fh", "vendor_specific"),
        ("10h", "field"),
        ("11h", "reserved"),
    ]


def test_a_title_gives_the_name_owner_acronym_and_offset_of_a_structure():
    """A generator names a structure by its plain name or its acronym, as CC of "CC -
    Controller Configuration", PXDCAP2 of the PCIe register at "PXCAP + 24h" and CH
    of "PDU Common Header (CH)", and lays registers out by their offsets"""

    from senfd.documents.spec import name_parts

    def parts(title, kind="other", unit="bytes", qualifier=None):
        structure = Structure(
            title=title,
            name=title,
            kind=kind,
            unit=unit,
            qualifier=qualifier,
            source=Source(document="example", figure_nr=1),
        )
        name_parts(structure)
        return structure

    cc = parts("CC - Controller Configuration", "register", "bits")
    assert (cc.name, cc.acronym, cc.owner) == ("Controller Configuration", "CC", None)
    identify = parts("Identify - Identify Controller", "data_structure")
    assert (identify.name, identify.owner, identify.acronym) == (
        "Identify Controller",
        "Identify",
        None,
    )
    header = parts("PDU Common Header (CH)")
    assert (header.name, header.acronym, header.qualifier) == (
        "PDU Common Header",
        "CH",
        None,
    )
    stamp = parts("Timestamp (Set Features)")
    assert (stamp.name, stamp.acronym, stamp.qualifier) == (
        "Timestamp",
        None,
        "Set Features",
    )
    name_parts(stamp)
    assert (stamp.name, stamp.qualifier) == ("Timestamp", "Set Features")
    bist = parts("BIST - Built-In Self Test (Optional)", "register", "bits")
    assert (bist.name, bist.acronym, bist.optional) == (
        "Built-In Self Test",
        "BIST",
        True,
    )
    capability = parts(
        "Offset PXCAP + 24h: PXDCAP2 - PCI Express Device Capabilities 2", unit="bits"
    )
    assert (
        capability.kind,
        capability.acronym,
        capability.offset_base,
        capability.offset,
    ) == (
        "register",
        "PXDCAP2",
        "PXCAP",
        0x24,
    )
    doorbell = parts(
        "Offset (1000h + ((2y) * (4 << CAP.DSTRD))): SQyTDBL - Submission Queue y Tail Doorbell",
        unit="bits",
    )
    assert (doorbell.acronym, doorbell.offset, doorbell.offset_formula) == (
        "SQyTDBL",
        None,
        "(1000h + ((2y) * (4 << CAP.DSTRD)))",
    )


def test_a_structure_has_a_key_unique_in_its_document_and_its_size():
    """The keys leave out what the document and the context give, as "Data Structure"
    and "I/O Command Set Specific", and add it back, then the owner and the qualifier,
    only where two keys would be the same, as of the Timestamp data structures of Set
    Features and Get Features, Base 2.4 Figures 479 and 480"""

    stem = "NVM Express Foo Command Set Specification, Revision 1-0"
    spec = document_of(
        figure_of(
            1,
            "Identify - Identify Namespace Data Structure",
            ("Bytes", "Description"),
            ("07:00", "Namespace Size (NSZE): The size."),
        ),
        figure_of(
            2,
            "Foo Command Set I/O Command Set Specific Identify Namespace Data Structure",
            ("Bytes", "Description"),
            ("07:00", "Namespace Capacity (NCAP): The capacity."),
        ),
        figure_of(
            3,
            "Foo Stamp - Data Structure for Set Features",
            ("Bytes", "Description"),
            ("05:00", "Foo Stamp (FSTAMP): The stamp."),
        ),
        figure_of(
            4,
            "Foo Stamp - Data Structure for Get Features",
            ("Bytes", "Description"),
            ("05:00", "Foo Stamp (FSTAMP): The stamp."),
        ),
        figure_of(
            5,
            "Ding - PRP Entry 1",
            ("Bits", "Description"),
            ("63:00", "PRP Entry 1 (PRP1): The entry."),
        ),
        figure_of(
            6,
            "Ring - PRP Entry 1",
            ("Bits", "Description"),
            ("63:00", "PRP Entry 1 (PRP1): The entry."),
        ),
        stem=stem,
    )
    keys = {s.source.figure_nr: s.key for s in spec.structures}
    assert keys == {
        1: "identify_namespace",
        2: "io_command_set_specific_identify_namespace",
        3: "foo_stamp_set_features",
        4: "foo_stamp_get_features",
        5: "ding_prp_entry_1",
        6: "ring_prp_entry_1",
    }
    names = {s.source.figure_nr: s.name for s in spec.structures}
    assert (names[1], names[3], names[5]) == (
        "Identify Namespace",
        "Foo Stamp",
        "PRP Entry 1",
    )
    sizes = {s.source.figure_nr: s.size for s in spec.structures}
    assert (sizes[1], sizes[3], sizes[5]) == (8, 6, 8)


def test_bytes_of_no_field_in_an_entry_of_groups_of_rows_are_an_erratum():
    """Source Range 1 of SLM 1.3 Figure 13 leaves out the reserved bytes 21:20 of the
    entry, which Source Range 0 lists"""

    spec = document_of(
        figure_of(
            13,
            "Foo Range Entries",
            ("Range", "Bytes", "Description"),
            ("Foo Range 0", "07:00", "Foo Start (FST): The start."),
            ("", "15:08", "Foo Length (FLEN): The length."),
            ("Foo Range 1", "23:16", "Foo Start (FST): The start."),
            ("Foo Range 1", "31:26", "Foo Length (FLEN): The length."),
        ),
    )
    (gap,) = [e for e in spec.errata if e.code == "layout-gap"]
    assert gap.message == "Bytes 24 to 25 are of no field, before 31:26 Foo Length"
