"""Per-instance application configuration, delivered as DIAL application properties.

The code ships channel-agnostic; everything specific to one application instance
("channel") — the client wording in prompts, the topics map, the iteration cap —
lives in DIAL Core as the instance's `applicationProperties`, validated against the
JSON schema generated from these models. DIAL Core (>= 0.41.0) fetches that schema
from the app's schema endpoint; `docs/generated-app-schema.json` is the committed
artifact of the same schema, kept in sync by `scripts/dump_app_schema.py`.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    SecretStr,
    field_validator,
    model_validator,
)

from dial_deep_research.utils.config_env import is_env_placeholder, replace_env_str

# Fixed deployment id the chat completion is registered under. Every application
# instance of the Deep Research type routes here; per-instance behavior comes from
# the fetched application properties, not from the deployment id.
DEPLOYMENT_NAME = "deep-research"

# Deployment id of the optional playground chat completion (registered only when
# `settings.enable_playground_channel` is set). It reuses the same application
# properties as the research deployment.
PLAYGROUND_DEPLOYMENT_NAME = "deep-research-playground"

# Deployment id of the inline-citations demo (registered only when
# `settings.enable_annotations_demo` is set). It reads no application properties:
# its reply is a fixed report exercising the citation mechanism.
ANNOTATIONS_DEMO_DEPLOYMENT_NAME = "deep-research-annotations-demo"

# The DIAL application-type meta-schema and this type's identity within it. The
# `$id` is a generic placeholder: instances reference the type by this value, and
# the DIAL Core `applicationTypeSchemas` entry must carry the same one.
DIAL_META_SCHEMA = "https://dial.epam.com/application_type_schemas/schema#"
APPLICATION_TYPE_SCHEMA_ID = "https://mydial.epam.com/custom_application_schemas/deep-research"
APPLICATION_TYPE_DISPLAY_NAME = "Deep Research"


def _expand_required_placeholder(value: Any) -> Any:
    """Require a bare `$env:{VAR}` placeholder and expand it from the environment.

    Rejects anything that is not exactly one `$env:{VAR}` placeholder — a plaintext value or
    the `$env:{VAR|default}` form alike: the value is referenced by env-var name only, never
    inline. A placeholder whose env var is unset raises, so a misconfigured value fails
    validation instead of silently passing the placeholder through.
    """
    if value is None:
        return None
    if not isinstance(value, str) or not is_env_placeholder(value):
        raise ValueError("must be a $env:{VAR} placeholder (no inline value, no default)")
    return replace_env_str(value, raise_if_missing=True)


class _ConnectionBundle(BaseModel):
    """Parsed direct-mode connection: the URL and its api-key, carried together as one unit.

    Not an application-property field itself — `MCPClientSettings.connection` stores the raw
    JSON string (a `SecretStr`) and this parses it on access, so the URL and api-key are never
    independently selectable in config.
    """

    model_config = ConfigDict(extra="forbid")

    url: HttpUrl
    api_key: SecretStr = Field(min_length=1)


# The retrieval servers this application is built against, and the reason the list is closed:
# a report's citations carry the ids and page numbers a server reports, and that shape is no
# part of the MCP protocol. A server outside this list may attribute its results in a form no
# citation format here can express — documents without pages, or web pages — so plugging one in
# is a change to the citation format and its parser, not a configuration entry.
MCPServerType = Literal["generic_rag", "statgpt"]

# What a report cites a server's sources as: a document by its id and cited page, a dataset by its
# URN. The distinction is the citation form rather than the server, which is why it is named here
# once rather than re-derived wherever a cited id has to be routed back to the server that issued
# it.
SourceKind = Literal["document", "dataset"]

# Which kind of source each supported server type serves. Written out per type rather than as a
# default plus one exception, so adding a server type raises here instead of quietly filing its
# sources under the other kind.
SOURCE_KIND_BY_SERVER_TYPE: dict[MCPServerType, SourceKind] = {
    "generic_rag": "document",
    "statgpt": "dataset",
}

# The order the References section writes its server tables in, by the kind of source each lists.
REFERENCES_TABLE_ORDER: tuple[SourceKind, ...] = ("dataset", "document")

# The one placeholder a document-metadata resource template carries. The app substitutes the cited
# ids for it literally rather than through `str.format`, which would choke on any other brace a URI
# may hold and would accept a template carrying placeholders the app does not fill.
DOCUMENT_IDS_PLACEHOLDER = "{document_ids}"


class DocumentMetadataSource(BaseModel):
    """Where a report's document titles and dates come from: which server, resource and keys.

    They travel together because the server, the resource and the title key are not usable alone,
    and the citation step wants one value rather than several that could disagree. The date key is
    optional: without it, no document card carries a publication date.
    """

    model_config = ConfigDict(frozen=True)

    server_name: str
    resource_template: str
    title_key: str
    date_key: str | None = None


class ReferenceColumn(BaseModel):
    """One column of a References table: the heading a reader sees, and the key it reads."""

    model_config = ConfigDict(frozen=True)

    heading: str = Field(
        min_length=1,
        description="The column's header text in the report's References table. A reader sees it,"
        " so write it in the language this channel's readers read.",
    )
    key: str = Field(
        min_length=1,
        description="The name the value is reported under — a key of a document's metadata"
        " object, a field of a dataset's catalogue record, or, in the glossary table, a field of a"
        " glossary term's record such as term or definition. A source that reports nothing usable"
        " under it leaves the cell empty, except in the first column, which falls back to the"
        " source's own identifier, or to the cited term in the glossary table.",
    )


class ReferencesTable(BaseModel):
    """How one kind of cited source is listed in the report's References section: one server's
    sources, or the cited glossary terms."""

    model_config = ConfigDict(frozen=True)

    title: str = Field(
        min_length=1,
        description="The sub-heading this table is written under, for example Documents, Datasets"
        " or Glossary. A reader sees it, so write it in the language this channel's readers read.",
    )
    columns: tuple[ReferenceColumn, ...] = Field(
        min_length=1,
        description="The table's columns, in the order they are rendered. The order matters beyond"
        " layout: the first column is the one a reader identifies a row by, so it is the one that"
        " falls back to the source's identifier — a document id, a dataset's URN, or the cited"
        " glossary term — when its key resolves nothing. Put the column naming the source first.",
    )


class GlossaryTools(BaseModel):
    """The glossary tools of a dataset server, and how cited glossary terms are listed."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    list_terms_tool: str = Field(
        min_length=1,
        description="Name of the server's tool that lists the glossary's terms. The application"
        " calls it with no arguments.",
    )
    definitions_tool: str = Field(
        min_length=1,
        description="Name of the server's tool that returns the definitions of named terms. The"
        ' application calls it with {"terms": [<term name>, ...]}.',
    )
    max_terms_per_definitions_call: int = Field(
        ge=1,
        description="The largest number of terms one call of the definitions tool may request."
        " Copy it from that tool's argument description: the server rejects a larger request"
        " whole, so the application never sends one.",
    )
    references_table: ReferencesTable = Field(
        description="How the glossary terms the report cites are listed in its References"
        " section: the sub-heading, and columns keyed by fields of a term's record, such as term"
        " and definition. The table follows the dataset and document tables.",
    )

    @model_validator(mode="after")
    def _validate_distinct_tools(self) -> GlossaryTools:
        """The two tools are called with different arguments, and their results are told apart by
        name, so one tool named for both roles would be called and read with the wrong shape."""
        if self.list_terms_tool == self.definitions_tool:
            raise ValueError(
                f"list_terms_tool and definitions_tool both name the same tool"
                f" {self.list_terms_tool!r}: the glossary needs one tool that lists the terms and"
                " another that returns their definitions"
            )
        return self


# The most pages one document-statistics listing requests. Each page is one sequential call before
# preparation starts, so the cap bounds how long the listing delays the turn's first reply. With
# the default page size it covers ten thousand documents.
MAX_DOCUMENT_PAGES = 10


class DocumentStats(BaseModel):
    """How the document server's collection is listed for the document statistics."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    @model_validator(mode="before")
    @classmethod
    def _refuse_a_date_key(cls, data: Any) -> Any:
        """The statistics read the server's `document_date_key`, which the citation card reads
        too. An admin who sets the key here gets an error that names where it goes."""
        if isinstance(data, dict) and "document_date_key" in data:
            raise ValueError(
                "document_stats does not take document_date_key: set document_date_key on the"
                " generic_rag server entry, where the document statistics and the citation card"
                " both read it"
            )
        return data

    list_documents_tool: str = Field(
        min_length=1,
        description="Name of the server's tool that lists the indexed documents with their"
        ' metadata. The application calls it with {"offset": <n>, "limit": <page_size>} and reads'
        " total_count and results from its answer, the shape of the Generic RAG list_documents"
        " tool.",
    )
    document_type_key: str | None = Field(
        default=None,
        min_length=1,
        description="The metadata key that holds a document's type, for example publication_type."
        " Set it to also report the statistics per type. A document whose value under this key"
        " is not a string belongs to no type.",
    )
    page_size: int = Field(
        default=1000,
        ge=1,
        description="How many documents one call of the list tool requests. Set it to cover the"
        " whole collection where the server allows, so one call lists every document: further"
        " pages are requested one after another, each delaying the turn's first reply, and a"
        f" collection that {MAX_DOCUMENT_PAGES} pages do not cover gets no statistics.",
    )


class DatasetStructureTool(BaseModel):
    """The configured dataset-structure tool and the server that advertises it."""

    model_config = ConfigDict(frozen=True)

    server_name: str
    tool_name: str


class ServerGlossary(BaseModel):
    """The configured glossary tools and the server that advertises them."""

    model_config = ConfigDict(frozen=True)

    server_name: str
    tools: GlossaryTools


class ServerReferencesTable(BaseModel):
    """One server's References table, with the kind of source that fills it.

    The two travel together because the citation step needs both to build a table: the table says
    how the rows are rendered, and the server type says which cited sources are its rows.
    """

    model_config = ConfigDict(frozen=True)

    server_type: MCPServerType
    table: ReferencesTable

    @property
    def source_kind(self) -> SourceKind:
        """Which cited sources fill this table: the ones this server's type serves."""
        return SOURCE_KIND_BY_SERVER_TYPE[self.server_type]


class MCPClientSettings(BaseModel):
    """Connection config for one MCP server the research agent connects to.

    Two mutually exclusive modes:
    - deployment: the MCP is a DIAL application reached through DIAL Core by deployment id.
      The per-request api-key is supplied by SDK header propagation and the request bearer
      token is forwarded for per-user access.
    - direct: a directly-reachable MCP whose URL and api-key come together in `connection`,
      the api-key sent in the `api-key` header.

    `connection` must be a `$env:{VAR}` placeholder, expanded from the app's environment at
    load time; the URL and api-key are bundled in one env var (not two config fields) so they
    cannot be independently selected. Access the parsed pair through `direct_connection`.
    """

    server_name: str = Field(
        min_length=1,
        description="Internal name for this server connection; must be unique across the list."
        " Arbitrary — it need not match any remote server name, and nothing routes on it. It"
        " labels this server in the application's logs, so name it after what the server"
        " serves for this channel rather than after the software it runs: server_type already"
        " says which retrieval server it is.",
    )
    server_type: MCPServerType = Field(
        description="Which supported retrieval server this is. generic_rag serves documents,"
        " which the report cites as [doc <id>, page <ix>]; statgpt serves datasets, cited as"
        " [dataset <id>]. The list of types is closed because the report's citations carry the"
        " ids and page numbers the server reports, and that is not part of the MCP protocol."
        " At most one server of each type may be configured: a citation names an id and never"
        " the server that issued it, so two servers of one type — each numbering its own"
        " content — would make an id ambiguous.",
    )
    deployment_id: str | None = Field(
        default=None,
        description="Deployment mode: DIAL deployment id of the MCP application, reached through"
        " Core. Mutually exclusive with connection.",
    )
    connection: Annotated[SecretStr | None, BeforeValidator(_expand_required_placeholder)] = Field(
        default=None,
        description="Direct mode: a $env:{VAR} placeholder (no inline value, no default)"
        ' resolving to a JSON object {"url": "...", "api_key": "..."} with the MCP server URL'
        " and its api-key. Mutually exclusive with deployment_id.",
    )
    tools_to_include: list[str] = Field(
        default_factory=list,
        description="Names of tools to include from this server. If empty, all tools are included.",
    )
    description: str | None = Field(
        default=None,
        min_length=1,
        description="What the models are told about this server's sources, on every turn: for a"
        " document server, typically a topics map of the publications it holds. Write here only"
        " what the application does not fetch itself. It fetches and shows the list of datasets,"
        " their structures when a dataset_structure_tool is configured, the glossary when a"
        " glossary is configured, and the number of documents and the publication dates they"
        " cover when document_stats is configured. A fact it fetches that is also written here is"
        " shown to the models twice, and goes stale when the server's content changes. The text"
        " may use Markdown headings: the models see it inside a tag of its own. A generic_rag"
        " server must set this field, document_stats, or both.",
    )
    file_sharing_tool: str | None = Field(
        default=None,
        description="Name of this server's tool that copies a cited document into the DIAL"
        " storage of the person reading the report and returns the URL of that copy, so a"
        " citation in the report can open the cited page. The application calls this tool"
        " itself when it delivers a report and never offers it to the research agent, so it"
        " does not have to appear in tools_to_include. Required on a generic_rag server, whose"
        " documents a report cites by id and page: without it every one of those citations is"
        " delivered as plain text, which is a broken document server rather than a choice. No"
        " other server type may set it — a dataset citation has no file to open — so exactly"
        " one configured server names one whenever any document is served at all.",
    )

    document_metadata_resource: str | None = Field(
        default=None,
        description="Name of this server's MCP resource serving document metadata, written as a"
        f" URI template with a {DOCUMENT_IDS_PLACEHOLDER} placeholder — for example"
        f" documents://metadata/{DOCUMENT_IDS_PLACEHOLDER}. The application reads it when it"
        " delivers a report, substituting the cited document ids joined with commas, and takes"
        " each document's title from it so a citation pill names the publication instead of its"
        " id. Set it together with document_title_key, which says where the title sits in the"
        " answer. Required on a generic_rag server, and only a generic_rag server may set it: a"
        " document id means nothing outside the server that issued it, so a channel without this"
        " resource labels every pill with a number the reader cannot place.",
    )
    document_title_key: str | None = Field(
        default=None,
        description="Key holding a document's human title in this channel's metadata, for example"
        " publication_title. The metadata resource answers with each document's metadata under"
        " the channel's own key names, so this says which of them to read. A document whose"
        " metadata has no usable value under this key keeps the doc <id>, page <ix> label. Set"
        " it together with document_metadata_resource, which is required on a generic_rag server;"
        " only a generic_rag server may set either.",
    )
    document_date_key: str | None = Field(
        default=None,
        min_length=1,
        description="Key holding a document's publication date in this channel's metadata, for"
        " example publication_date. With it, the popup card and the pill of a document citation"
        " show the publication date as the metadata gives it, and the document statistics read"
        " their dates under it. A value that is not an ISO 8601 date, or a date and time, counts"
        " for no statistics. Without it, no card or pill shows a publication date, and"
        " document_stats cannot be set. Only a generic_rag server may set it.",
    )

    list_datasets_tool: str | None = Field(
        default=None,
        description="Name of this server's tool listing the datasets this channel exposes. The"
        " application calls it at the start of every turn and shows its answer to the models, so"
        " they know which datasets exist. It reads the same answer when it delivers a report, to"
        " learn a cited dataset's name and the address of its page, so a dataset citation becomes"
        " a pill that opens that page, or the dataset's data explorer link when the payload under"
        " client_meta_key reports one. The tool takes no arguments and answers with the whole"
        " catalogue. It stays available to the research agent whenever tools_to_include offers it,"
        " and the agent calls it when the application's own call failed."
        " Required on a statgpt server, and only a statgpt server may set it: without it every"
        " dataset citation is delivered as a bare URN in square brackets, which names nothing the"
        " reader can open.",
    )

    dataset_structure_tool: str | None = Field(
        default=None,
        description="Name of this server's tool that returns the structure of one dataset, called"
        ' with {"dataset_id": <id>}, where the id is a record\'s id in the list_datasets_tool'
        " answer. When set, the application calls it for every listed dataset at the start of"
        " every turn and shows the structures to the models next to the list. Showing the"
        " datasets is designed for a channel with about ten datasets, because the whole list and"
        " every structure reach every model call that plans the research, runs it or writes the"
        " report. Leave it unset to show the list without the structures. It need not appear in"
        " tools_to_include: whether the research agent is offered the tool stays that filter's"
        " decision. Only a statgpt server may set it.",
    )

    glossary: GlossaryTools | None = Field(
        default=None,
        description="This server's glossary tools. Set it whenever the server exposes glossary"
        " tools that the research agent would be offered anyway, which is when tools_to_include"
        " is empty or already names them. With it, the application fetches the glossary at the"
        " start of every turn and shows it to the models, tells the report writer to use the"
        " glossary's terminology and how to cite a term, and lists the cited terms in the"
        " References section. Without it, none of that happens. The tools need not appear in"
        " tools_to_include. Only a statgpt server may set it.",
    )

    document_stats: DocumentStats | None = Field(
        default=None,
        description="How to list this server's documents for the document statistics. With it,"
        " the application lists every document at the start of every turn and shows the models"
        " how many documents there are and which publication dates they cover, overall and per"
        f" type when document_type_key is set. It requests at most {MAX_DOCUMENT_PAGES} pages. When"
        f" a page cannot be listed, or {MAX_DOCUMENT_PAGES} pages do not reach the total, the models are told for that turn that the"
        " list of documents could not be obtained. Without it, the application makes no document"
        " call. The publication dates are read under document_date_key, which must be set with"
        " it. The list tool need not appear in tools_to_include. Only a generic_rag server may"
        " set it.",
    )

    client_meta_key: str | None = Field(
        default=None,
        description="The key under which this server's tool results carry their client payload"
        " in the MCP result's _meta, for example acme.example.org/client. The key is built from a"
        " namespace set in the dataset server's own channel configuration, so copy it from there;"
        " it is matched character for character. The application reads two payloads under this"
        " key. From a data-query tool's results it reads the address that opens each query in the"
        " data explorer, so a [data_query <id>] citation becomes a pill that opens the cited data"
        " and its dataset is listed in the References section. From the list_datasets_tool"
        " result it reads each dataset's data explorer link, which a [dataset <id>] citation and"
        " the dataset's References row then open in place of the dataset's page. The dataset"
        " server's channel must enable the payload on both tools, with the same namespace."
        " Required on a statgpt server, and only a statgpt server may set it: without it every"
        " data-query citation is delivered as a bare id in square brackets.",
    )

    references_table: ReferencesTable = Field(
        description="How this server's cited sources are listed in the report's References section:"
        " the sub-heading the table is written under, and its columns. The application builds that"
        " section itself from what the servers reported about the sources the report cites, so this"
        " is where a channel says what a row holds. Required on every server, whatever it serves:"
        " a server without a table is a server whose cited sources cannot be listed. The section is"
        " built for every report, and the report structure has no say in whether it is — it names"
        " only the sections the report writer writes.",
    )

    @property
    def document_metadata(self) -> DocumentMetadataSource | None:
        """Where this server serves document titles from, or `None` when it names none.

        The two fields are validated as a pair, so either both are set or neither is.
        """
        if self.document_metadata_resource is None or self.document_title_key is None:
            return None
        return DocumentMetadataSource(
            server_name=self.server_name,
            resource_template=self.document_metadata_resource,
            title_key=self.document_title_key,
            date_key=self.document_date_key,
        )

    @property
    def direct_connection(self) -> _ConnectionBundle:
        """Parse the direct-mode `connection` JSON into its URL and api-key.

        Only valid in direct mode (`connection` set). Raises on a missing, malformed, or
        incomplete bundle — the same parse runs at load time so misconfig fails validation.
        """
        if self.connection is None:
            raise ValueError("connection is not set (not a direct-mode server)")
        return _ConnectionBundle.model_validate_json(self.connection.get_secret_value())

    @model_validator(mode="after")
    def _validate_mode(self) -> MCPClientSettings:
        """Require exactly one mode: direct (connection) or deployment (deployment_id)."""
        if self.connection is not None:
            if self.deployment_id:
                raise ValueError("deployment_id and connection cannot be set at the same time")
            # Parse eagerly so a malformed bundle fails validation now, not mid-request.
            _ = self.direct_connection
        elif not self.deployment_id:
            raise ValueError("either deployment_id or connection must be set")
        return self

    # Declared after the mode check on purpose: pydantic runs `mode="after"` validators in
    # declaration order, and a server with no usable connection at all is the more fundamental
    # misconfiguration, so its error is the one the operator should be shown first.
    @model_validator(mode="after")
    def _validate_file_sharing_tool(self) -> MCPClientSettings:
        """The file-sharing tool belongs to the document server, and it must name one.

        A `generic_rag` server serves the documents a report cites by id and page, and such a
        citation is only useful when the reader can open the cited page — which needs the copy
        this tool makes in the reader's own storage. A document server configured without the
        tool delivers every document citation as plain text, so it is refused here rather than
        costing every report its citations.

        No other type may name one. A `statgpt` server has datasets to cite and no files to
        share, so a tool named there would never be called for a dataset citation; and were it
        to serve documents too, their ids would collide with the document server's, which is
        the ambiguity `ApplicationProperties._validate_one_server_per_type` exists to refuse.
        Since at most one server of each type is configured, these two halves together make
        "at most one server names a file-sharing tool" a consequence rather than a third check.
        """
        if self.server_type == "generic_rag" and not self.file_sharing_tool:
            raise ValueError(
                "a generic_rag server must name its file_sharing_tool: the documents it serves"
                " are cited by id and page, and a citation can only be opened through the copy"
                " that tool makes in the reader's own storage"
            )
        if self.server_type != "generic_rag" and self.file_sharing_tool:
            raise ValueError(
                f"only a generic_rag server may set file_sharing_tool, and this one is"
                f" {self.server_type}: the tool exists to make a cited document readable, and"
                " the documents a report cites come from the document server"
            )
        return self

    @model_validator(mode="after")
    def _validate_document_metadata(self) -> MCPClientSettings:
        """The title fields belong to the document server, and it must name both of them.

        A document citation carries an id that means something only inside the server that
        issued it, so the reader is shown the publication's name instead — which the app can
        only learn by reading it back from that server. A document server that names no
        metadata resource therefore labels every pill with an internal identifier, and it is
        refused here rather than at every delivery.

        Set one without the other and neither works — a URI with no key names nothing to take,
        a key with no URI has nothing to take it from — so a half-configured pair is refused
        with an error of its own.
        """
        resource = self.document_metadata_resource
        title_key = self.document_title_key
        named = [
            name
            for name, value in (
                ("document_metadata_resource", resource),
                ("document_title_key", title_key),
            )
            if value
        ]
        if self.server_type != "generic_rag":
            if named:
                raise ValueError(
                    f"only a generic_rag server may set {' and '.join(named)}, and this one is"
                    f" {self.server_type}: the titles label document citations, and the documents"
                    " a report cites come from the document server"
                )
            return self
        if not named:
            raise ValueError(
                "a generic_rag server must name its document_metadata_resource and"
                " document_title_key: its documents are cited by id and page, and the id is"
                " internal to the server, so without them every citation pill labels the source"
                " with a number the reader cannot place"
            )
        if not resource or not title_key:
            raise ValueError(
                "document_metadata_resource and document_title_key are set together or not at"
                f" all, and only {named[0]} was given: the resource says where to read the"
                " metadata and the key says which value in it is the title, so one without the"
                " other resolves no title"
            )
        if resource.count(DOCUMENT_IDS_PLACEHOLDER) != 1:
            raise ValueError(
                f"document_metadata_resource must carry the {DOCUMENT_IDS_PLACEHOLDER}"
                f" placeholder exactly once, because the cited document ids are substituted for"
                f" it; got: {resource}"
            )
        return self

    @model_validator(mode="after")
    def _validate_list_datasets_tool(self) -> MCPClientSettings:
        """The list-datasets tool belongs to the dataset server, and it must name one.

        A `[dataset <urn>]` marker names no server, so the app matches every cited URN against
        the one configured dataset server's catalogue. A second server answering about dataset
        ids would make that match ambiguous, which is why only a `statgpt` server may name the
        tool — the same split `file_sharing_tool` has, from the other side.

        Required for the reason the file-sharing tool is: it is the only way a cited id becomes
        something the reader can open. Without it every dataset citation is delivered as a URN in
        square brackets, an identifier that means nothing outside the server that issued it, so a
        dataset server configured without the tool is refused rather than costing every report
        its dataset pills.
        """
        if self.server_type == "statgpt" and not self.list_datasets_tool:
            raise ValueError(
                "a statgpt server must name its list_datasets_tool: the datasets it serves are"
                " cited by URN, and that tool is the only thing that turns a URN into a dataset"
                " name and a page the reader can open"
            )
        if self.server_type != "statgpt" and self.list_datasets_tool:
            raise ValueError(
                f"only a statgpt server may set list_datasets_tool, and this one is"
                f" {self.server_type}: the tool names the datasets a report cites and gives each"
                " of them a page address, and those come from the dataset server"
            )
        return self

    @model_validator(mode="after")
    def _validate_dataset_structure_tool(self) -> MCPClientSettings:
        """Only the dataset server may name a dataset-structure tool.

        The structures describe the datasets the list-datasets tool reports, and only a `statgpt`
        server names that tool. Optional, because a channel may show the list alone.
        """
        if self.server_type != "statgpt" and self.dataset_structure_tool:
            raise ValueError(
                f"server {self.server_name!r} is {self.server_type}, and only a statgpt server"
                " may name a dataset_structure_tool: the structures describe the datasets the"
                " dataset server lists"
            )
        return self

    @model_validator(mode="after")
    def _validate_glossary(self) -> MCPClientSettings:
        """Only the dataset server may declare a glossary: the glossary is served by it."""
        if self.server_type != "statgpt" and self.glossary is not None:
            raise ValueError(
                f"server {self.server_name!r} is {self.server_type}, and only a statgpt server"
                " may declare a glossary: the glossary is served by the dataset server"
            )
        return self

    @field_validator("description")
    @classmethod
    def _validate_description_not_blank(cls, value: str | None) -> str | None:
        # `min_length` counts spaces, and a blank description would tell the models nothing.
        if value is not None and not value.strip():
            raise ValueError("must not be blank")
        return value

    @model_validator(mode="after")
    def _validate_documents_are_described(self) -> MCPClientSettings:
        """A document server must tell the models something about its documents: the preparation
        prompt says nothing outside the listed data sources is reachable during research."""
        if (
            self.server_type == "generic_rag"
            and self.description is None
            and self.document_stats is None
        ):
            raise ValueError(
                f"server {self.server_name!r} is a generic_rag server and sets neither description"
                " nor document_stats: set at least one, so the models are told what documents it"
                " holds"
            )
        return self

    @model_validator(mode="after")
    def _validate_document_stats(self) -> MCPClientSettings:
        """Only the document server may configure document statistics: it serves the documents.
        The statistics report publication dates, so they need the server's date key."""
        if self.server_type != "generic_rag" and self.document_stats is not None:
            raise ValueError(
                f"server {self.server_name!r} is {self.server_type}, and only a generic_rag server"
                " may configure document statistics: the documents are served by the document"
                " server"
            )
        if self.document_stats is not None and self.document_date_key is None:
            raise ValueError(
                f"server {self.server_name!r} sets document_stats and no document_date_key: the"
                " statistics report the documents' publication dates, which they read under"
                " document_date_key"
            )
        return self

    @model_validator(mode="after")
    def _validate_document_date_key(self) -> MCPClientSettings:
        """Only the document server may name a date key: the dates are of its documents."""
        if self.server_type != "generic_rag" and self.document_date_key is not None:
            raise ValueError(
                f"server {self.server_name!r} is {self.server_type}, and only a generic_rag server"
                " may set document_date_key: the publication dates are of the documents the"
                " document server serves"
            )
        return self

    @model_validator(mode="after")
    def _validate_references_table_order(self) -> MCPClientSettings:
        """The server's References table has a place in the fixed table order.

        The order is written out by source kind, so a server type whose kind it leaves out would
        otherwise pass validation and fail only when a report's References section is built.
        """
        source_kind = SOURCE_KIND_BY_SERVER_TYPE[self.server_type]
        if source_kind not in REFERENCES_TABLE_ORDER:
            raise ValueError(
                f"server {self.server_name!r} is {self.server_type}, whose {source_kind} sources"
                " have no place in REFERENCES_TABLE_ORDER, so its References table cannot be"
                " written: add the source kind to that order"
            )
        return self

    @model_validator(mode="after")
    def _validate_client_meta_key(self) -> MCPClientSettings:
        """The client meta key belongs to the dataset server, and it must name one.

        A `[data_query <id>]` marker names no server, so a second server reporting query ids
        would make a citation ambiguous — the reason only a `statgpt` server may set the key.

        Required because the report writer cites every data-query fact by query id, and the
        payload under this key is the only thing that turns such an id into a data explorer link
        and a References row. A dataset server without it would deliver every such citation as a
        bare id, so it is refused here rather than at every delivery.
        """
        if self.server_type == "statgpt" and not self.client_meta_key:
            raise ValueError(
                f"statgpt server {self.server_name!r} must name its client_meta_key: a"
                " dataset server must name the key, because its data-query citations are"
                " resolved through the payload its tool results carry under it"
            )
        if self.server_type != "statgpt" and self.client_meta_key:
            raise ValueError(
                f"server {self.server_name!r} is {self.server_type}, and only a statgpt server"
                " may name a client meta key: data queries are what the dataset server runs"
            )
        return self


class ReportSection(BaseModel):
    """One section of the report structure, which is one section the report writer writes.

    `description` is the single home for that section's rules — what belongs in it, how to render
    it, any table columns it carries. It is passed verbatim to the report writer and to
    report-review, so changing a section's behavior means editing this one string.

    The References section is no section of this list: the application builds and appends it
    (`references_section_name` and `references_section_empty_text` are its whole configuration),
    which is why an unknown field is refused here rather than ignored. A stored structure still
    carrying the withdrawn `references_section` flag would otherwise keep a References entry the
    writer is then asked to write beside the one the app appends.
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        description="The section's heading in the report.",
    )
    description: str = Field(
        min_length=1,
        description="Everything the report writer and the review step need to know about this"
        " section's content: its purpose, what belongs in it, how to render it, any table columns."
        " This is the only place a section's rules live.",
    )
    protected: bool = Field(
        default=False,
        description="Whether this section survives any user instruction. A protected section can be"
        " neither dropped nor restyled by anything the user asked for, and neither can the rules in"
        " its description. At least one section must be protected.",
    )


# How long one filter item on a data-query citation's card may be when the channel sets nothing.
DEFAULT_DATA_QUERY_CARD_FILTER_MAX_LINE_CHARS = 80

# What the References section shows when the report cited nothing. It is the section's whole
# content in that case, so it is written as prose a reader reads rather than as instructions.
_REFERENCES_EMPTY_TEXT = "This report cites no source: the research found no citable evidence."

DEFAULT_REPORT_STRUCTURE: list[ReportSection] = [
    ReportSection(
        name="Overview",
        description="The question as research understood it, and the kinds of source that research"
        " covered, in a few sentences. Do not give the answer here. Do not say what one source"
        " lacks, and do not describe how research searched.",
    ),
    ReportSection(
        name="Key Findings",
        description="The direct answer to what the query in `<research_question>` asks for,"
        " whatever kind of ask it is, such as a value, a trend, a comparison, a cause or a list."
        " What only the approved plan asks for is not part of the answer. Give it in Additional"
        " context, never in Key Findings. When the query asks about two or more topics, give each"
        " topic a `###` sub-section, the first topic too, and start each sub-section with its"
        " answer. A topic is a separate question of the query. Example: the level of unemployment,"
        " and the causes of its change. Before the sub-sections, you can give a short answer to the"
        " whole query that no single sub-section gives. Do not answer one topic there. Write it"
        " only when it helps the reader. Example: inflation has peaked in two of the three regions"
        " that the query asks about. When the"
        " query asks about one topic, start with the most direct answer. Then give the values and"
        " details behind it. When the answer needs no details, give only the answer."
        " When the sources give no exact answer, give here the nearest answer that they give."
        " Do not give context here. Example: when the user asks for a forecast, the baseline"
        " forecast is the answer. When the user asks for scenarios, the scenario values are the"
        " answer.",
        protected=True,
    ),
    ReportSection(
        name="Additional context",
        description="Context: content from the sources that the query does not ask for, but that"
        " helps the reader read the answer. What only the approved plan asks for goes here. Say in"
        " one clause how each item bears on the answer."
        " Do not give the answer here. Example: when the user asks only for a forecast, the"
        " scenario values are context. When the user asks only for scenarios, the baseline"
        " forecast is context.",
    ),
]


# What may stand between the words of a forbidden phrase: white space, including a line break, a
# hyphen, a soft hyphen, and the Unicode hyphens and dashes.
PHRASE_WORD_SEPARATORS = r"[\s\-\u00ad\u2010-\u2015]+"


def phrase_words(text: str) -> list[str]:
    """The words of a phrase or a name, split where white space, hyphens or dashes stand."""
    return [word for word in re.split(PHRASE_WORD_SEPARATORS, text.strip()) if word]


def phrase_key(text: str) -> str:
    """The words of a phrase in one spelling, so that two spellings of one phrase compare equal."""
    return " ".join(word.casefold() for word in phrase_words(text))


def phrase_pattern(text: str, *, ignore_case: bool) -> re.Pattern[str]:
    """`text` as whole words, with any separator of `PHRASE_WORD_SEPARATORS` between its words."""
    body = PHRASE_WORD_SEPARATORS.join(re.escape(word) for word in phrase_words(text))
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE if ignore_case else 0)


class RuleStep(StrEnum):
    """The steps a quality rule can instruct: the five research steps and the preparation agent,
    which only client rules instruct. Each value is the rule's field for it."""

    RESEARCH_AGENT = "research_agent"
    RESEARCH_REVIEW = "research_review"
    REPORT_WRITER = "report_writer"
    REPORT_REVIEW_BLIND = "report_review_blind"
    REPORT_REVIEW_GROUNDED = "report_review_grounded"
    PREPARATION_AGENT = "preparation_agent"


# The steps that run after the plan is approved, which the application's generic rules instruct.
RESEARCH_STEPS: tuple[RuleStep, ...] = tuple(
    step for step in RuleStep if step is not RuleStep.PREPARATION_AGENT
)


class QualityRule(BaseModel):
    """One rule, as the instruction it gives each step.

    A rule's parts live together so that they cannot drift apart: what the research agent is asked
    to retrieve, what research review counts as a gap, what the writer presents and what a report
    review checks are one edit. A check is judged by one of the two report reviews, so a rule sets
    at most one of their parts. The application's generic rules and a channel's client rules share
    this shape.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(
        min_length=1,
        description="The rule's name. Each step's prompt shows the rule's part under this name.",
    )
    research_agent: str | None = Field(
        default=None,
        min_length=1,
        description="What the research agent does for this rule. The research agent can only call"
        " tools, so ask it only to search, list, query or read, never to write, note, summarise or"
        " compare.",
    )
    research_review: str | None = Field(
        default=None,
        min_length=1,
        description="What research review counts as a gap for this rule, or does not. A next step it"
        " writes becomes the research agent's instruction, so it asks only for retrievals.",
    )
    report_writer: str | None = Field(
        default=None,
        min_length=1,
        description="What the report writer does for this rule.",
    )
    report_review_blind: str | None = Field(
        default=None,
        min_length=1,
        description="What the blind review checks for this rule. It sees the draft, the question,"
        " the plan and the data sources, but not the research findings, so a check must be"
        " decidable from the draft. It is shown without the rule's writer part, so it names what"
        " it checks rather than referring to the writer part. Put a check that keeps content out"
        " of the report here. Set at most one of report_review_blind and report_review_grounded.",
    )
    report_review_grounded: str | None = Field(
        default=None,
        min_length=1,
        description="What the grounded review checks for this rule. It sees the draft and the"
        " research findings, so a check may compare the report with its sources. It also judges the"
        " draft against the client rules' writer parts, but is not shown the blind parts, so a"
        " check that keeps content out of the report belongs in report_review_blind, where the rule"
        " on removing excluded content and the check that every fact of the question is answered"
        " both rely on it. Set at most one of report_review_blind and report_review_grounded.",
    )
    preparation_agent: str | None = Field(
        default=None,
        min_length=1,
        description="What the preparation agent does for this rule. Before research starts, it"
        " restates the user's query, writes the research plan and talks to the user. Set this part"
        " for a rule that must hold in the query, the plan and those messages as well as in the"
        " report, such as a term the channel never uses. Only client rules set it.",
    )
    forbidden_phrases: list[str] = Field(
        default_factory=list,
        description="Phrases that the report, the research query and the plan must not use, for a"
        " rule about a term the channel never uses. Before Deep Research shows one of these texts,"
        " it looks for each phrase, ignoring case and treating spaces, line breaks, hyphens and"
        " dashes between its words alike. A small model then rewords each sentence that uses a"
        " phrase as this rule's report_writer part says, or its preparation_agent part for the"
        " query and the plan. A phrase stays only in the name of a source: a publication, a"
        " publication series, a dataset or a data series. It does not stay in a quotation, also"
        " when the sources or the user wrote the phrase. Set report_writer or preparation_agent"
        " with it. Only client rules set it.",
    )
    allowed_names: list[str] = Field(
        default_factory=list,
        description="Names that hold one of this rule's forbidden phrases and always stay as"
        " written, such as the name of a dataset, a data series or a publication. Write each name"
        " exactly as the sources write it, in the same case. The names of the channel's datasets"
        " and the titles of the documents a report cites need no entry here.",
    )

    def part(self, step: RuleStep) -> str | None:
        """The rule's instruction to `step`, or `None` when it gives that step none."""
        value: str | None = getattr(self, step.value)
        return value

    @field_validator("name", *(step.value for step in RuleStep))
    @classmethod
    def _validate_not_blank(cls, value: str | None) -> str | None:
        # `min_length` counts spaces, and a blank part would render as a heading with no text.
        if value is not None and not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("name")
    @classmethod
    def _validate_name_is_one_line(cls, value: str) -> str:
        # The name is rendered as a `###` heading, which a line break would split.
        if "\n" in value or "\r" in value:
            raise ValueError("must be a single line")
        return value

    @model_validator(mode="after")
    def _validate_some_part_is_set(self) -> QualityRule:
        if all(self.part(step) is None for step in RuleStep):
            raise ValueError(
                f"quality rule {self.name!r} sets no part; set at least one of"
                f" {[step.value for step in RuleStep]}"
            )
        return self

    @field_validator("forbidden_phrases")
    @classmethod
    def _validate_phrases(cls, value: list[str]) -> list[str]:
        keys = [phrase_key(phrase) for phrase in value]
        if any(not key for key in keys):
            raise ValueError("every forbidden phrase must hold at least one word")
        duplicates = sorted({key for key in keys if keys.count(key) > 1})
        if duplicates:
            raise ValueError(f"duplicate forbidden phrase(s): {duplicates}")
        return value

    @model_validator(mode="after")
    def _validate_phrase_rule(self) -> QualityRule:
        if self.allowed_names and not self.forbidden_phrases:
            raise ValueError(
                f"quality rule {self.name!r} sets allowed_names without forbidden_phrases"
            )
        if self.forbidden_phrases and self.report_writer is None and self.preparation_agent is None:
            # The rewording follows one of these two parts, so a rule with phrases needs one.
            raise ValueError(
                f"quality rule {self.name!r} sets forbidden_phrases without report_writer or"
                " preparation_agent, which say what to write instead"
            )
        for name in self.allowed_names:
            # A name without a phrase exempts nothing, so it is a mistake in the configuration.
            if not any(
                phrase_pattern(phrase, ignore_case=True).search(name)
                for phrase in self.forbidden_phrases
            ):
                raise ValueError(
                    f"allowed name {name!r} holds none of the forbidden phrases of quality rule"
                    f" {self.name!r}"
                )
        return self

    @model_validator(mode="after")
    def _validate_one_review(self) -> QualityRule:
        # A check is judged by the one review that can decide it, so a rule never gives both.
        if self.report_review_blind is not None and self.report_review_grounded is not None:
            raise ValueError(
                f"quality rule {self.name!r} sets both report_review_blind and"
                " report_review_grounded; a rule sets at most one of the two"
            )
        return self


class Prompts(BaseModel):
    """Per-instance content injected into the prompt templates.

    Unknown fields are rejected, so a field set in the wrong place fails validation instead of
    being dropped silently. What the models are told about a server's sources is that server's
    `description`, not a field of this model.
    """

    model_config = ConfigDict(extra="forbid")

    client_name: str = Field(
        min_length=1,
        description="Name of the client using the Deep Research",
    )
    agent_name: str = Field(
        min_length=1,
        description="Name the agent uses to introduce itself in prompts",
    )
    client_rules: list[QualityRule] = Field(
        default_factory=list,
        description="This channel's own rules: what the research steps must do differently for this"
        " channel's sources, such as how its datasets document their methodology, which tool"
        " lists its documents, or which metadata key holds a publication's date. Each rule gives"
        " any of these steps an instruction: the preparation agent, the research agent, research"
        " review, the report writer, and one of the two report reviews. A research step's prompt"
        " shows these rules after the application's generic rules, and a client rule is followed"
        " where it is more specific than a generic one. Rule names must be unique.",
    )

    @model_validator(mode="after")
    def _validate_unique_client_rule_names(self) -> Prompts:
        names = [rule.name for rule in self.client_rules]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"duplicate client rule name(s): {duplicates}")
        return self

    @model_validator(mode="after")
    def _validate_unique_forbidden_phrases(self) -> Prompts:
        # Two rules for one phrase could ask for two different replacements.
        keys = [
            phrase_key(phrase) for rule in self.client_rules for phrase in rule.forbidden_phrases
        ]
        duplicates = sorted({key for key in keys if keys.count(key) > 1})
        if duplicates:
            raise ValueError(f"forbidden phrase(s) set by more than one client rule: {duplicates}")
        return self


class ApplicationProperties(BaseModel):
    """One application instance's configuration ("channel")."""

    max_research_iterations: int = Field(
        default=5,
        ge=1,
        description="Max number of research iterations (research-agent → research-review loops)"
        " before the report is forced",
    )
    max_research_graph_steps: int = Field(
        default=500,
        ge=1,
        description="Max super-steps in one execution of the research graph, passed to LangGraph"
        " as recursion_limit. A super-step is one iteration over the graph nodes: nodes that run"
        " in parallel belong to the same super-step, sequential ones to separate super-steps. The"
        " count is per graph execution, and a nested graph counts as an execution of its own, so"
        " this is not a total for the DIAL turn (one user message and the assistant's reply to"
        " it). Treat it as a safety stop for research that does not finish on its own, not as a"
        " way to tune research depth: hitting the limit raises GraphRecursionError and the turn"
        " fails with an error. Raise it if long research legitimately runs out of super-steps.",
    )
    default_report_structure: list[ReportSection] = Field(
        default=DEFAULT_REPORT_STRUCTURE,
        min_length=1,
        description="The ordered sections the report writer writes, each rendered as a Markdown"
        " `##` heading. Section names must be unique and at least one section must be protected."
        " The References section is not one of them: the application appends it to every report,"
        " under the heading references_section_name. Report-wide rules (the word ceiling, the ban"
        " on confidence scores and processing times, the inline citation format) are not"
        " configured here — only the sections and what belongs in them.",
    )
    max_report_words: int = Field(
        default=2750,
        ge=1,
        description="The report's word ceiling, counted as whitespace-separated tokens of the"
        " report's Markdown. The count leaves out the inline citations, so it measures the report's"
        " prose rather than its sourcing. The References section is outside it because it is"
        " outside the draft: the application appends that section after the report is settled, so"
        " its length never consumes the writer's budget. Enforced by reviewing the finished report"
        " and revising it, never by cutting text off: a report over the ceiling is rewritten to fit"
        " while the version budget allows, and always ends at a complete sentence.",
    )
    max_report_versions: int = Field(
        default=3,
        ge=1,
        description="How many report versions may be written in one turn. Version 1 is the first"
        " draft; each later version is a rewrite the review demanded, costing one report call plus"
        " one report review. The last permitted version is delivered without another review — its"
        " verdict could not be acted on. 1 means the first draft is delivered unreviewed, with no"
        " review at all.",
    )
    references_section_name: str = Field(
        default="References",
        min_length=1,
        description="The heading the application writes the report's References section under. The"
        " application builds that section itself, from what the servers reported about the sources"
        " the report cites, so this names a section the report writer never writes. A reader sees"
        " it, so write it in the language this channel's readers read.",
    )
    references_section_empty_text: str = Field(
        default=_REFERENCES_EMPTY_TEXT,
        min_length=1,
        description="What the References section says when the report cited no source at all. It is"
        " the whole of the section in that case — a report with nothing to cite says so rather than"
        " showing a bare heading — and the only prose an app-built section holds. A reader sees it,"
        " so write it in the language this channel's readers read.",
    )
    max_pill_title_chars: int | None = Field(
        default=None,
        ge=10,
        description="How much of a citation pill's leading part it shows — a cited document's"
        " publication title, or a cited dataset's name, or that dataset's identifier where no name"
        " resolved — the ellipsis counted within it. It also limits the name on a References row's"
        " pill. Null, the default, shows every label whole. Set a number if your client has no room"
        " for long names: a pill is a narrow element and also carries the client's own count"
        " marker when it stands for several sources, and the client does not shorten the label"
        " itself. What follows the leading part of an inline pill — a document's cited page, the"
        " word dataset — is appended after the shortening and is never lost to a long name, and"
        " the citation card keeps the name whole regardless of this value.",
    )
    data_query_card_filter_max_line_chars: int = Field(
        default=DEFAULT_DATA_QUERY_CARD_FILTER_MAX_LINE_CHARS,
        ge=10,
        description="How long one filter line on a data-query citation's card may be, the ellipsis"
        " counted within it. The card lists what the cited query selected, one line per filtered"
        " dimension, such as * Country: United States, Germany; a longer line is cut to this"
        " length. The pill's link opens the whole selection, so a cut line loses nothing the"
        " reader cannot reach. Set it to what your client's citation card has room for.",
    )
    mcp_servers: list[MCPClientSettings] = Field(
        min_length=1,
        description="MCP servers the research agent connects to. At least one is required;"
        " server_name must be unique across the list.",
    )
    prompts: Prompts

    @model_validator(mode="after")
    def _validate_unique_server_names(self) -> ApplicationProperties:
        names = [server.server_name for server in self.mcp_servers]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"duplicate MCP server_name(s): {duplicates}")
        return self

    @model_validator(mode="after")
    def _validate_one_server_per_type(self) -> ApplicationProperties:
        """At most one MCP server of each supported type.

        Every server of one type numbers its own content, and a citation carries that number
        without saying which server issued it — `[doc 442, page 3]` for a document,
        `[dataset ABC:DEF]` for a dataset. Two servers of one type therefore make an id
        ambiguous, with nothing in the marker, the retrieval result or the MCP protocol able to
        tell the two apart. The configuration is refused rather than resolved by guessing, and
        supporting several servers of one type means qualifying a citation with its source
        first.

        The ambiguity costs the reader rather than only the logs: a cited id is resolved back
        against its server — a document id to the file-sharing tool, a dataset id to the
        catalogue — so two servers shipping the same id would let a pill open the wrong source.
        """
        names_by_type: dict[str, list[str]] = {}
        for server in self.mcp_servers:
            names_by_type.setdefault(server.server_type, []).append(server.server_name)
        repeated = {
            server_type: names for server_type, names in names_by_type.items() if len(names) > 1
        }
        if repeated:
            raise ValueError(
                "at most one MCP server of each type may be configured;"
                f" more than one was given for: {repeated}"
            )
        return self

    @model_validator(mode="after")
    def _validate_report_structure(self) -> ApplicationProperties:
        """Unique section names, and at least one protected section.

        Uniqueness mirrors `_validate_unique_server_names`: duplicate headings make "every
        configured section is present" ambiguous. The protected-section floor keeps configuration
        from producing a report whose every section a user instruction may remove.
        """
        sections = self.default_report_structure
        names = [section.name for section in sections]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"duplicate report section name(s): {duplicates}")
        if not any(section.protected for section in sections):
            raise ValueError(
                "default_report_structure must contain at least one section with protected=true"
            )
        return self

    @model_validator(mode="after")
    def _validate_no_section_claims_the_references_heading(self) -> ApplicationProperties:
        """No configured section carries the heading the app writes its References section under.

        The app appends that section to every report, so a section of the same name is one the
        report writer is told to write — by the structure it must reproduce — and told not to
        write, by the rule naming the appended section. The reader would see the heading twice.

        Compared case-folded and stripped, because the collision is about the heading a reader
        sees rather than about an exact string: `references` and `References` render the same. The
        error names both halves of the fix, the section and the property, since either can change.
        """
        wanted = self.references_section_name.strip().casefold()
        claimed = [
            section.name
            for section in self.default_report_structure
            if section.name.strip().casefold() == wanted
        ]
        if claimed:
            raise ValueError(
                "no section may be named like the appended References section"
                f" (references_section_name={self.references_section_name!r});"
                f" rename the section or the property: {claimed}"
            )
        return self

    @property
    def file_sharing_tool(self) -> str | None:
        """The configured file-sharing tool's name, or `None` when no server names one.

        At most one server can name one — only a `generic_rag` server may, and at most one
        server of each type is configured — so this reads the single name rather than choosing
        between candidates. `None` means the configuration has no document server, and its
        reports carry every citation marker as the report writer wrote it.
        """
        return next(
            (server.file_sharing_tool for server in self.mcp_servers if server.file_sharing_tool),
            None,
        )

    @property
    def references_tables(self) -> list[ServerReferencesTable]:
        """Each server's References table, datasets first and documents second.

        The order is the order the tables are written in, and it is fixed by the kind of source a
        table lists, whatever order the servers are configured in. The glossary table follows
        them, and is not among these. Every server carries a table, so this never selects between
        candidates — it pairs each table with the server type that says which cited sources fill
        it.
        """
        tables = [
            ServerReferencesTable(server_type=server.server_type, table=server.references_table)
            for server in self.mcp_servers
        ]
        return sorted(tables, key=lambda entry: REFERENCES_TABLE_ORDER.index(entry.source_kind))

    @property
    def document_metadata(self) -> DocumentMetadataSource | None:
        """Where cited documents' titles come from, or `None` when no document server is
        configured.

        At most one server can name one, for the reason `file_sharing_tool` gives: only a
        `generic_rag` server may, and at most one server of each type is configured. A document
        server must name one, so `None` means this channel serves no documents at all — the same
        configuration that leaves `file_sharing_tool` unset.
        """
        return next(
            (
                source
                for server in self.mcp_servers
                if (source := server.document_metadata) is not None
            ),
            None,
        )

    @property
    def source_kinds(self) -> frozenset[SourceKind]:
        """The kinds of source this channel's configured servers give it: documents, datasets,
        or both."""
        return frozenset(
            SOURCE_KIND_BY_SERVER_TYPE[server.server_type] for server in self.mcp_servers
        )

    @property
    def list_datasets_tool(self) -> str | None:
        """The configured list-datasets tool's name, or `None` when no dataset server is
        configured.

        At most one server can name one, for the reason `file_sharing_tool` gives: only a
        `statgpt` server may, and at most one server of each type is configured. A dataset server
        must name one, so `None` means this channel serves no datasets at all, and its reports
        cite none.
        """
        return next(
            (server.list_datasets_tool for server in self.mcp_servers if server.list_datasets_tool),
            None,
        )

    @property
    def dataset_server(self) -> MCPClientSettings | None:
        """The configured `statgpt` server, or `None` when the channel serves no datasets.

        At most one server of each type is configured, so there is nothing to choose between.
        """
        return next(
            (server for server in self.mcp_servers if server.server_type == "statgpt"), None
        )

    @property
    def document_server(self) -> MCPClientSettings | None:
        """The configured `generic_rag` server, or `None` when the channel serves no documents.

        At most one server of each type is configured, so there is nothing to choose between.
        """
        return next(
            (server for server in self.mcp_servers if server.server_type == "generic_rag"), None
        )

    @property
    def dataset_structure_tool(self) -> DatasetStructureTool | None:
        """The configured dataset-structure tool and its server, or `None` when none is named.

        Only the dataset server may name one, and at most one is configured.
        """
        server = self.dataset_server
        if server is None or server.dataset_structure_tool is None:
            return None
        return DatasetStructureTool(
            server_name=server.server_name, tool_name=server.dataset_structure_tool
        )

    @property
    def glossary(self) -> ServerGlossary | None:
        """The configured glossary tools and their server, or `None` when no glossary is set.

        Only the dataset server may declare one, and at most one is configured.
        """
        server = self.dataset_server
        if server is None or server.glossary is None:
            return None
        return ServerGlossary(server_name=server.server_name, tools=server.glossary)

    @property
    def client_meta_key(self) -> str | None:
        """The configured client meta key, or `None` when no dataset server is configured.

        At most one server can name one, for the reason `list_datasets_tool` gives.
        """
        return next(
            (server.client_meta_key for server in self.mcp_servers if server.client_meta_key),
            None,
        )

    @classmethod
    def model_json_schema(  # type: ignore[override]
        cls, *args: Any, include_dial_fields: bool = True, **kwargs: Any
    ) -> dict[str, Any]:
        """Generate the DIAL application-type schema for this model.

        This schema is what DIAL Core fetches from the app's schema endpoint; the DIAL
        editor (the admin UI) renders it as the configuration form for an instance's
        `applicationProperties`. The editor renders each root property from its own
        self-contained schema, so nested models are inlined (see `_inline_root_refs`)
        instead of being left as `$ref`s.

        Root properties get a `dial:meta` block (`dial:propertyKind`, `dial:propertyOrder`)
        the editor reads for field ordering. With `include_dial_fields`, the root also
        carries the type identity (`$id`, `$schema`, display name, header flag); the schema
        endpoint serves the schema without it, because DIAL Core supplies those from its
        `applicationTypeSchemas` entry.
        """
        schema = super().model_json_schema(*args, **kwargs)
        _inline_root_refs(schema)
        for order, prop_schema in enumerate(schema["properties"].values(), start=1):
            prop_schema["dial:meta"] = {
                "dial:propertyKind": "server",
                "dial:propertyOrder": order,
            }
        if include_dial_fields:
            schema = {
                "$schema": DIAL_META_SCHEMA,
                "$id": APPLICATION_TYPE_SCHEMA_ID,
                "dial:applicationTypeDisplayName": APPLICATION_TYPE_DISPLAY_NAME,
                "dial:appendApplicationPropertiesHeader": False,
                **schema,
            }
        return schema


def _inline_root_refs(schema: dict[str, Any]) -> None:
    """Inline every `$ref` under the root properties and drop `$defs`, so each is self-contained.

    The DIAL editor renders each root property from its own schema and does not resolve
    `$ref`/`$defs`, but pydantic emits nested models as `$ref`s into `$defs`. So `$defs` is
    lifted out up front and every `$ref` beneath a root property is replaced with the model it
    points to, at whatever depth — a model inside a list item inside another model included,
    which is the shape an MCP server entry's References table has. The final guard catches a
    `$ref` the walk did not reach rather than emitting one that now dangles.
    """
    defs = schema.pop("$defs", {})
    for name, prop_schema in schema.get("properties", {}).items():
        schema["properties"][name] = _inline_refs(prop_schema, defs, ())
    if "$ref" in json.dumps(schema):
        raise ValueError("nested $refs below root properties are not supported")


def _inline_refs(node: Any, defs: dict[str, Any], expanding: tuple[str, ...]) -> Any:
    """Return `node` with every `$ref` beneath it resolved from `defs`.

    `expanding` names the models already being expanded on this branch, so a model that refers
    to itself raises instead of expanding for ever: an inlined schema has to be a finite
    document, and a recursive one cannot be written without `$ref`.

    Each target is copied before expansion, because one model referenced from two places would
    otherwise be inlined once and reused half-expanded.
    """
    if isinstance(node, list):
        return [_inline_refs(item, defs, expanding) for item in node]
    if not isinstance(node, dict):
        return node
    ref = node.pop("$ref", None)
    if ref is not None:
        name = ref.removeprefix("#/$defs/")
        if name in expanding:
            raise ValueError(f"a recursive model cannot be inlined: {name}")
        target = _inline_refs(deepcopy(defs[name]), defs, (*expanding, name))
        # Keep sibling keys (e.g. a field description) alongside the inlined body.
        return {**target, **node}
    return {key: _inline_refs(value, defs, expanding) for key, value in node.items()}
