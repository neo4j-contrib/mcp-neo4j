import json
import keyword
from collections import Counter
from typing import Any

from pydantic import BaseModel, Field, ValidationInfo, field_validator
from rdflib import OWL, RDF, RDFS, XSD, Graph, Namespace, URIRef

from .utils import (
    convert_data_modeling_mcp_property_type_to_neo4j_graphrag_python_package_schema_property_type,
    convert_neo4j_type_to_python_type,
    convert_screaming_snake_case_to_pascal_case,
)

NODE_COLOR_PALETTE = [
    ("#e3f2fd", "#1976d2"),  # Light Blue / Blue
    ("#f3e5f5", "#7b1fa2"),  # Light Purple / Purple
    ("#e8f5e8", "#388e3c"),  # Light Green / Green
    ("#fff3e0", "#f57c00"),  # Light Orange / Orange
    ("#fce4ec", "#c2185b"),  # Light Pink / Pink
    ("#e0f2f1", "#00695c"),  # Light Teal / Teal
    ("#f1f8e9", "#689f38"),  # Light Lime / Lime
    ("#fff8e1", "#ffa000"),  # Light Amber / Amber
    ("#e8eaf6", "#3f51b5"),  # Light Indigo / Indigo
    ("#efebe9", "#5d4037"),  # Light Brown / Brown
    ("#fafafa", "#424242"),  # Light Grey / Dark Grey
    ("#e1f5fe", "#0277bd"),  # Light Cyan / Cyan
    ("#f9fbe7", "#827717"),  # Light Yellow-Green / Olive
    ("#fff1f0", "#d32f2f"),  # Light Red / Red
    ("#f4e6ff", "#6a1b9a"),  # Light Violet / Violet
    ("#e6f7ff", "#1890ff"),  # Very Light Blue / Bright Blue
]


def _generate_relationship_pattern(
    start_node_label: str, relationship_type: str, end_node_label: str
) -> str:
    "Helper function to generate a pattern for a relationship."
    return f"(:{start_node_label})-[:{relationship_type}]->(:{end_node_label})"


def _is_arrows_key(value: str) -> bool:
    return value.rpartition("|")[2].strip().upper() == "KEY"


class PropertySource(BaseModel):
    "The source of a property."

    column_name: str | None = Field(
        default=None, description="The column name this property maps to, if known."
    )
    table_name: str | None = Field(
        default=None,
        description="The name of the table this property's column is in, if known. May also be the name of a file.",
    )
    location: str | None = Field(
        default=None,
        description="The location of the property, if known. May be a file path, URL, etc.",
    )


class Property(BaseModel):
    "A Neo4j Property."

    name: str = Field(description="The name of the property. Should be in camelCase.")
    type: str = Field(
        default="STRING",
        description="The Neo4j type of the property. Should be all caps.",
    )
    source: PropertySource | None = Field(
        default=None, description="The source of the property, if known."
    )
    description: str | None = Field(
        default=None, description="The description of the property"
    )

    @field_validator("type")
    def validate_type(cls, v: str) -> str:
        "Validate the type."

        return v.upper()

    @classmethod
    def from_arrows(cls, arrows_property: dict[str, str]) -> "Property":
        "Convert an Arrows Property in dict format to a Property."

        description = None

        if "|" in list(arrows_property.values())[0]:
            prop_props = [
                x.strip() for x in list(arrows_property.values())[0].split("|")
            ]

            prop_type = prop_props[0]
            description = prop_props[1] if prop_props[1].lower() != "key" else None
        else:
            prop_type = list(arrows_property.values())[0]

        return cls(
            name=list(arrows_property.keys())[0],
            type=prop_type,
            description=description,
        )

    def to_arrows(self, is_key: bool = False) -> dict[str, Any]:
        "Convert a Property to an Arrows property dictionary. Final JSON string formatting is done at the data model level."
        value = f"{self.type}"
        if self.description:
            value += f" | {self.description}"
        if is_key:
            value += " | KEY"
        return {
            self.name: value,
        }

    def to_pydantic_model_str(self) -> str:
        """
        Convert a Property to a Pydantic model field line.

        Returns
        -------
        str
            The Pydantic model field line.

        Examples
        --------
        >>> Property(name="name", type="STRING", description="The name of the property").to_pydantic_model_str()
        'name: str = Field(..., description="The name of the property")'
        """

        # Check if property name is a Python reserved keyword
        field_name = self.name
        is_keyword = keyword.iskeyword(self.name)

        # If it's a reserved keyword, append underscore to field name
        if is_keyword:
            field_name = f"{self.name}_"

        base = f"{field_name}: {convert_neo4j_type_to_python_type(self.type)}"

        if self.description or is_keyword:
            # Escape double quotes in description
            escaped_desc = (
                self.description.replace('"', '\\"') if self.description else ""
            )

            # Build Field parameters
            field_params = []
            field_params.append("...")
            if self.description:
                field_params.append(f'description="{escaped_desc}"')
            if is_keyword:
                field_params.append(f'alias="{self.name}"')

            desc = f" = Field({', '.join(field_params)})"
        else:
            desc = ""

        return base + desc

    def to_neo4j_graphrag_python_package_property_dict(
        self, required_property: bool = False
    ) -> dict[str, str]:
        """
        Convert a Property to a Neo4j Graphrag Python Package Property dictionary.

        Parameters
        ----------
        required_property : bool
            Whether the property is required.

        Returns
        -------
        dict[str, str]
            The Neo4j Graphrag Python Package Property dictionary.

        Examples
        --------
        >>> Property(name="id", type="STRING", description="The ID of the person").to_neo4j_graphrag_python_package_property_dict()
        {'name': 'id', 'type': 'STRING', 'description': 'The ID of the person', 'required': True}
        """
        return {
            "name": self.name,
            "type": convert_data_modeling_mcp_property_type_to_neo4j_graphrag_python_package_schema_property_type(
                self.type
            ),
            "description": self.description if self.description else "",
            "required": required_property,
        }

    @classmethod
    def from_neo4j_graphrag_python_package_property_dict(
        cls, property_dict: dict[str, Any]
    ) -> "Property":
        """
        Convert a Neo4j Graphrag Python Package Property dictionary to a Property.

        Parameters
        ----------
        property_dict : dict[str, Any]
            The Neo4j Graphrag Python Package Property dictionary.

        Returns
        -------
        Property
            The Property object.

        Examples
        --------
        >>> Property.from_neo4j_graphrag_python_package_property_dict({"name": "id", "type": "STRING", "description": "The ID", "required": True})
        Property(name='id', type='STRING', description='The ID')
        """
        description = property_dict.get("description")
        if description == "":
            description = None

        return cls(
            name=property_dict["name"],
            type=property_dict["type"].replace("_", " "),
            description=description,
        )


class Node(BaseModel):
    "A Neo4j Node."

    label: str = Field(
        description="The label of the node. Should be in PascalCase.", min_length=1
    )
    key_property: Property = Field(description="The key property of the node")
    properties: list[Property] = Field(
        default_factory=list, description="The properties of the node"
    )
    description: str | None = Field(
        default=None, description="The description of the node"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="The metadata of the node. This should only be used when converting data models.",
    )

    @field_validator("properties")
    def validate_properties(
        cls, properties: list[Property], info: ValidationInfo
    ) -> list[Property]:
        "Validate the properties."
        properties = [p for p in properties if p.name != info.data["key_property"].name]

        counts = Counter([p.name for p in properties])
        for name, count in counts.items():
            if count > 1:
                raise ValueError(
                    f"Property {name} appears {count} times in node {info.data['label']}"
                )
        return properties

    def add_property(self, prop: Property) -> None:
        "Add a new property to the node."
        if prop.name in [p.name for p in self.properties]:
            raise ValueError(
                f"Property {prop.name} already exists in node {self.label}"
            )
        self.properties.append(prop)

    def remove_property(self, prop: Property) -> None:
        "Remove a property from the node."
        try:
            self.properties.remove(prop)
        except ValueError:
            pass

    @property
    def all_properties_dict(self) -> dict[str, str]:
        "Return a dictionary of all properties of the node. {property_name: property_type}"
        props = {p.name: p.type for p in self.properties} if self.properties else {}
        if self.key_property:
            props.update({self.key_property.name: f"{self.key_property.type} | KEY"})
        return props

    def get_mermaid_config_str(self) -> str:
        "Get the Mermaid configuration string for the node."
        props = [f"<br/>{self.key_property.name}: {self.key_property.type} | KEY"]
        props.extend([f"<br/>{p.name}: {p.type}" for p in self.properties])
        return f'{self.label}("{self.label}{"".join(props)}")'

    @classmethod
    def from_arrows(cls, arrows_node_dict: dict[str, Any]) -> "Node":
        "Convert an Arrows Node to a Node."
        props = [
            Property.from_arrows({k: v})
            for k, v in arrows_node_dict["properties"].items()
            if not _is_arrows_key(v)
        ]
        keys = [
            {k: v}
            for k, v in arrows_node_dict["properties"].items()
            if _is_arrows_key(v)
        ]
        key_prop = Property.from_arrows(keys[0]) if keys else None
        metadata = {
            "position": arrows_node_dict["position"],
            "caption": arrows_node_dict["caption"],
            "style": arrows_node_dict["style"],
        }
        return cls(
            label=arrows_node_dict["labels"][0],
            key_property=key_prop,
            properties=props,
            metadata=metadata,
        )

    def to_arrows(
        self, default_position: dict[str, float] = {"x": 0.0, "y": 0.0}
    ) -> dict[str, Any]:
        "Convert a Node to an Arrows Node dictionary. Final JSON string formatting is done at the data model level."
        props = dict()
        [props.update(p.to_arrows(is_key=False)) for p in self.properties]
        props.update(self.key_property.to_arrows(is_key=True))
        return {
            "id": self.label,
            "labels": [self.label],
            "properties": props,
            "style": self.metadata.get("style", {}),
            "position": self.metadata.get("position", default_position),
            "caption": self.metadata.get("caption", ""),
        }

    def get_cypher_ingest_query_for_many_records(self) -> str:
        """
        Generate a Cypher query to ingest a list of Node records into a Neo4j database.
        This query takes a parameter $records that is a list of dictionaries, each representing a Node record.
        """
        formatted_props = ", ".join(
            [f"{p.name}: record.{p.name}" for p in self.properties]
        )
        return f"""UNWIND $records as record
MERGE (n: {self.label} {{{self.key_property.name}: record.{self.key_property.name}}})
SET n += {{{formatted_props}}}"""

    def get_cypher_constraint_query(self) -> str:
        """
        Generate a Cypher query to create a NODE KEY constraint on the node.
        This creates a range index on the key property of the node and enforces uniqueness and existence of the key property.
        """
        return f"CREATE CONSTRAINT {self.label}_constraint IF NOT EXISTS FOR (n:{self.label}) REQUIRE (n.{self.key_property.name}) IS NODE KEY"

    def to_pydantic_model_str(self) -> str:
        """
            Convert a Node to a Pydantic model class string.
            `node_label` is a class variable and not exported when calling `.model_dump()` or `.model_dump_json()`

            Returns
            -------
            str
                The Pydantic model class as a string.

            Examples
            --------
            >>> Node(label="Person", key_property=Property(name="id", type="STRING", description="The ID of the person"), properties=[Property(name="name", type="STRING", description="The name of the person")]).to_pydantic_model_str()
            "class Person(BaseModel):
        id: str = Field(..., description='The ID of the person')
        name: str = Field(..., description='The name of the person')"
        """
        props = [self.key_property.to_pydantic_model_str()] + [
            p.to_pydantic_model_str() for p in self.properties
        ]

        # Add docstring if description is present
        docstring = ""
        if self.description:
            # Escape triple quotes in description
            escaped_desc = self.description.replace('"""', r"\"\"\"")
            docstring = f'\n    """{escaped_desc}"""'

        # Extract newline to avoid backslash in f-string
        props_joined = "\n    ".join(props)
        return f"""class {self.label}(BaseModel):{docstring}
    node_label: ClassVar[str] = \"{self.label}\"

    {props_joined}"""

    def to_neo4j_graphrag_python_package_node_dict(self) -> dict[str, str]:
        """
        Convert a Node to a Neo4j Graphrag Python Package Node dictionary.

        Returns
        -------
        dict[str, str]
            The Neo4j Graphrag Python Package Node dictionary.

        Examples
        --------
        >>> Node(label="Person", key_property=Property(name="id", type="STRING", description="The ID of the person"), properties=[Property(name="name", type="STRING", description="The name of the person")]).to_neo4j_graphrag_python_package_node_dict()
        {'label': 'Person', 'description': '', 'properties': [{'name': 'id', 'type': 'STRING', 'description': 'The ID of the person', 'required': True}, {'name': 'name', 'type': 'STRING', 'description': 'The name of the person', 'required': False}]}
        """
        props = [
            self.key_property.to_neo4j_graphrag_python_package_property_dict(
                required_property=True
            )
        ] + [
            p.to_neo4j_graphrag_python_package_property_dict(required_property=False)
            for p in self.properties
        ]
        return {
            "label": self.label,
            "description": self.description if self.description else "",
            "properties": props,
        }

    @classmethod
    def from_neo4j_graphrag_python_package_node_dict(
        cls, node_dict: dict[str, Any]
    ) -> "Node":
        """
        Convert a Neo4j Graphrag Python Package Node dictionary to a Node.
        If no key property is found (required=True), then the first property in the list is used as the key property.

        Parameters
        ----------
        node_dict : dict[str, Any]
            The Neo4j Graphrag Python Package Node dictionary.

        Returns
        -------
        Node
            The Node object.

        Examples
        --------
        >>> Node.from_neo4j_graphrag_python_package_node_dict({"label": "Person", "description": "", "properties": [{"name": "id", "type": "STRING", "description": "The ID", "required": True}, {"name": "name", "type": "STRING", "description": "Name", "required": False}]})
        Node(label='Person', key_property=Property(name='id', type='STRING', description='The ID'), properties=[Property(name='name', type='STRING', description='Name')])
        """
        properties_list = node_dict.get("properties", [])
        assert len(properties_list) > 0, (
            f"Node {node_dict.get('label')} must have at least one property. If only one property, it will be used as the key property."
        )

        key_prop_idx = 0
        for idx, prop_dict in enumerate(properties_list):
            # we take the first required property as the key property
            if prop_dict.get("required", False):
                key_prop_idx = idx
                break

        key_property_dict = properties_list.pop(key_prop_idx)

        key_property = Property.from_neo4j_graphrag_python_package_property_dict(
            key_property_dict
        )
        properties = [
            Property.from_neo4j_graphrag_python_package_property_dict(prop_dict)
            for prop_dict in properties_list
        ]

        description = node_dict.get("description")
        if description == "":
            description = None

        return cls(
            label=node_dict["label"],
            key_property=key_property,
            properties=properties,
            description=description,
        )


class Relationship(BaseModel):
    "A Neo4j Relationship."

    type: str = Field(
        description="The type of the relationship. Should be in SCREAMING_SNAKE_CASE.",
        min_length=1,
    )
    start_node_label: str = Field(description="The label of the start node")
    end_node_label: str = Field(description="The label of the end node")
    key_property: Property | None = Field(
        default=None, description="The key property of the relationship, if any."
    )
    properties: list[Property] = Field(
        default_factory=list, description="The properties of the relationship, if any."
    )
    description: str | None = Field(
        default=None, description="The description of the relationship"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="The metadata of the relationship. This should only be used when converting data models.",
    )

    @field_validator("properties")
    def validate_properties(
        cls, properties: list[Property], info: ValidationInfo
    ) -> list[Property]:
        "Validate the properties."
        if info.data.get("key_property"):
            properties = [
                p for p in properties if p.name != info.data["key_property"].name
            ]

        counts = Counter([p.name for p in properties])
        for name, count in counts.items():
            if count > 1:
                raise ValueError(
                    f"Property {name} appears {count} times in relationship {_generate_relationship_pattern(info.data['start_node_label'], info.data['type'], info.data['end_node_label'])}"
                )
        return properties

    def add_property(self, prop: Property) -> None:
        "Add a new property to the relationship."
        if prop.name in [p.name for p in self.properties]:
            raise ValueError(
                f"Property {prop.name} already exists in relationship {self.pattern}"
            )
        self.properties.append(prop)

    def remove_property(self, prop: Property) -> None:
        "Remove a property from the relationship."
        try:
            self.properties.remove(prop)
        except ValueError:
            pass

    @property
    def pattern(self) -> str:
        "Return the pattern of the relationship."
        return _generate_relationship_pattern(
            self.start_node_label, self.type, self.end_node_label
        )

    @property
    def all_properties_dict(self) -> dict[str, str]:
        "Return a dictionary of all properties of the relationship. {property_name: property_type}"

        props = {p.name: p.type for p in self.properties} if self.properties else {}
        if self.key_property:
            props.update({self.key_property.name: f"{self.key_property.type} | KEY"})
        return props

    def get_mermaid_config_str(self) -> str:
        "Get the Mermaid configuration string for the relationship."
        props = (
            [f"<br/>{self.key_property.name}: {self.key_property.type} | KEY"]
            if self.key_property
            else []
        )
        props.extend([f"<br/>{p.name}: {p.type}" for p in self.properties])
        return f"{self.start_node_label} -->|{self.type}{''.join(props)}| {self.end_node_label}"

    @classmethod
    def from_arrows(
        cls,
        arrows_relationship_dict: dict[str, Any],
        node_id_to_label_map: dict[str, str],
    ) -> "Relationship":
        "Convert an Arrows Relationship to a Relationship."
        props = [
            Property.from_arrows({k: v})
            for k, v in arrows_relationship_dict["properties"].items()
            if not _is_arrows_key(v)
        ]
        keys = [
            {k: v}
            for k, v in arrows_relationship_dict["properties"].items()
            if _is_arrows_key(v)
        ]
        key_prop = Property.from_arrows(keys[0]) if keys else None
        metadata = {
            "style": arrows_relationship_dict["style"],
        }
        return cls(
            type=arrows_relationship_dict["type"],
            start_node_label=node_id_to_label_map[arrows_relationship_dict["fromId"]],
            end_node_label=node_id_to_label_map[arrows_relationship_dict["toId"]],
            key_property=key_prop,
            properties=props,
            metadata=metadata,
        )

    def to_arrows(self) -> dict[str, Any]:
        "Convert a Relationship to an Arrows Relationship dictionary. Final JSON string formatting is done at the data model level."
        props = dict()
        [props.update(p.to_arrows(is_key=False)) for p in self.properties]
        if self.key_property:
            props.update(self.key_property.to_arrows(is_key=True))
        return {
            "fromId": self.start_node_label,
            "toId": self.end_node_label,
            "type": self.type,
            "properties": props,
            "style": self.metadata.get("style", {}),
        }

    def get_cypher_ingest_query_for_many_records(
        self, start_node_key_property_name: str, end_node_key_property_name: str
    ) -> str:
        """
        Generate a Cypher query to ingest a list of Relationship records into a Neo4j database.
        The sourceId and targetId properties are used to match the start and end nodes.
        This query takes a parameter $records that is a list of dictionaries, each representing a Relationship record.
        """
        formatted_props = ", ".join(
            [f"{p.name}: record.{p.name}" for p in self.properties]
        )
        key_prop = (
            f" {{{self.key_property.name}: record.{self.key_property.name}}}"
            if self.key_property
            else ""
        )
        query = f"""UNWIND $records as record
MATCH (start: {self.start_node_label} {{{start_node_key_property_name}: record.sourceId}})
MATCH (end: {self.end_node_label} {{{end_node_key_property_name}: record.targetId}})
MERGE (start)-[:{self.type}{key_prop}]->(end)"""
        if formatted_props:
            query += f"""
SET end += {{{formatted_props}}}"""
        return query

    def get_cypher_constraint_query(self) -> str | None:
        """
        Generate a Cypher query to create a RELATIONSHIP KEY constraint on the relationship.
        This creates a range index on the key property of the relationship and enforces uniqueness and existence of the key property.
        """
        if self.key_property:
            return f"CREATE CONSTRAINT {self.type}_constraint IF NOT EXISTS FOR ()-[r:{self.type}]->() REQUIRE (r.{self.key_property.name}) IS RELATIONSHIP KEY"
        else:
            return None

    def to_pydantic_model_str(
        self, start_node_key_property: Property, end_node_key_property: Property
    ) -> str:
        """
        Convert a Relationship to a Pydantic model class string.
        This model contains the start and end node key properties and any properties of the relationship as fields.
        Class variables are also included and not exported when calling `.model_dump()` or `.model_dump_json()`
        * start_node_label
        * end_node_label
        * pattern
        * relationship_type

        Parameters
        ----------
        start_node_key_property : Property
            The key property of the start node.
        end_node_key_property : Property
            The key property of the end node.

        Returns
        -------
        str
            The Pydantic model class as a string.
        """
        key_prop_list = (
            [self.key_property.to_pydantic_model_str()] if self.key_property else []
        )
        props = key_prop_list + [p.to_pydantic_model_str() for p in self.properties]

        start_node_key_prop_field = f"start_node_{self.start_node_label}_{start_node_key_property.to_pydantic_model_str()}"
        end_node_key_prop_field = f"end_node_{self.end_node_label}_{end_node_key_property.to_pydantic_model_str()}"

        type_pascal_case = convert_screaming_snake_case_to_pascal_case(self.type)

        # Add docstring if description is present
        docstring = ""
        if self.description:
            # Escape triple quotes in description
            escaped_desc = self.description.replace('"""', r"\"\"\"")
            docstring = f'\n    """{escaped_desc}"""'

        # Build properties section with proper indentation
        # Extract newline to avoid backslash in f-string
        props_joined = '\n    '.join(props)
        props_section = f"\n    {props_joined}\n" if props else ""

        return f"""class {type_pascal_case}(BaseModel):{docstring}
    relationship_type: ClassVar[str] = \"{self.type}\"
    start_node_label: ClassVar[str] = \"{self.start_node_label}\"
    end_node_label: ClassVar[str] = \"{self.end_node_label}\"
    pattern: ClassVar[str] = \"{self.pattern}\"

    {start_node_key_prop_field}
    {end_node_key_prop_field}{props_section}"""

    def to_neo4j_graphrag_python_package_relationship_dict(self) -> dict[str, str]:
        """
        Convert a Relationship to a Neo4j Graphrag Python Package Relationship dictionary.

        Returns
        -------
        dict[str, str]
            The Neo4j Graphrag Python Package Relationship dictionary.
        """
        props = (
            [
                self.key_property.to_neo4j_graphrag_python_package_property_dict(
                    required_property=True
                )
            ]
            if self.key_property
            else []
        )

        props += (
            [
                p.to_neo4j_graphrag_python_package_property_dict(
                    required_property=False
                )
                for p in self.properties
            ]
            if self.properties
            else []
        )

        return {
            "label": self.type,
            "description": self.description if self.description else "",
            "properties": props,
        }

    def to_neo4j_graphrag_python_package_relationship_pattern(
        self,
    ) -> tuple[str, str, str]:
        """
        Convert a Relationship to a Neo4j Graphrag Python Package Relationship pattern tuple.

        Returns
        -------
        tuple[str, str, str]
            The Neo4j Graphrag Python Package Relationship pattern tuple.

        Examples
        --------
        >>> Relationship(type="LIVES_IN", start_node_label="Person", end_node_label="City").to_neo4j_graphrag_python_package_data_model_pattern()
        ('Person', 'LIVES_IN', 'City')
        """
        return (self.start_node_label, self.type, self.end_node_label)

    @classmethod
    def from_neo4j_graphrag_python_package_relationship_dict(
        cls,
        relationship_dict: dict[str, Any],
        start_node_label: str,
        end_node_label: str,
    ) -> "Relationship":
        """
        Convert a Neo4j Graphrag Python Package Relationship dictionary to a Relationship.

        Parameters
        ----------
        relationship_dict : dict[str, Any]
            The Neo4j Graphrag Python Package Relationship dictionary.
        start_node_label : str
            The label of the start node.
        end_node_label : str
            The label of the end node.

        Returns
        -------
        Relationship
            The Relationship object.

        Examples
        --------
        >>> Relationship.from_neo4j_graphrag_python_package_relationship_dict({"label": "LIVES_IN", "description": "", "properties": []}, "Person", "City")
        Relationship(type='LIVES_IN', start_node_label='Person', end_node_label='City', properties=[])
        """
        properties_list = relationship_dict.get("properties", [])

        # Separate key property (required=True) from other properties
        key_property_dict = None
        other_properties = []

        for prop_dict in properties_list:
            if prop_dict.get("required", False):
                key_property_dict = prop_dict
            else:
                other_properties.append(prop_dict)

        key_property = None
        if key_property_dict:
            key_property = Property.from_neo4j_graphrag_python_package_property_dict(
                key_property_dict
            )

        properties = [
            Property.from_neo4j_graphrag_python_package_property_dict(prop_dict)
            for prop_dict in other_properties
        ]

        description = relationship_dict.get("description")
        if description == "":
            description = None

        return cls(
            type=relationship_dict["label"],
            start_node_label=start_node_label,
            end_node_label=end_node_label,
            key_property=key_property,
            properties=properties,
            description=description,
        )


class DataModel(BaseModel):
    "A Neo4j Graph Data Model."

    nodes: list[Node] = Field(
        default_factory=list, description="The nodes of the data model"
    )
    relationships: list[Relationship] = Field(
        default_factory=list, description="The relationships of the data model"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="The metadata of the data model. This should only be used when converting data models.",
    )

    @field_validator("nodes")
    def validate_nodes(cls, nodes: list[Node]) -> list[Node]:
        "Validate the nodes."

        counts = Counter([n.label for n in nodes])
        for label, count in counts.items():
            if count > 1:
                raise ValueError(
                    f"Node with label {label} appears {count} times in data model"
                )
        return nodes

    @field_validator("relationships")
    def validate_relationships(
        cls, relationships: list[Relationship], info: ValidationInfo
    ) -> list[Relationship]:
        "Validate the relationships."

        # ensure source and target nodes exist
        for relationship in relationships:
            if relationship.start_node_label not in [
                n.label for n in info.data["nodes"]
            ]:
                raise ValueError(
                    f"Relationship {relationship.pattern} has a start node that does not exist in data model"
                )
            if relationship.end_node_label not in [n.label for n in info.data["nodes"]]:
                raise ValueError(
                    f"Relationship {relationship.pattern} has an end node that does not exist in data model"
                )

        return relationships

    @property
    def nodes_dict(self) -> dict[str, Node]:
        "Return a dictionary of the nodes of the data model. {node_label: node_dict}"
        return {n.label: n for n in self.nodes}

    @property
    def relationships_dict(self) -> dict[str, Relationship]:
        "Return a dictionary of the relationships of the data model. {relationship_pattern: relationship_dict}"
        return {r.pattern: r for r in self.relationships}

    def add_node(self, node: Node) -> None:
        "Add a new node to the data model."
        if node.label in [n.label for n in self.nodes]:
            raise ValueError(
                f"Node with label {node.label} already exists in data model"
            )
        self.nodes.append(node)

    def add_relationship(self, relationship: Relationship) -> None:
        "Add a new relationship to the data model."
        if relationship.pattern in [r.pattern for r in self.relationships]:
            raise ValueError(
                f"Relationship {relationship.pattern} already exists in data model"
            )
        self.relationships.append(relationship)

    def remove_node(self, node_label: str) -> None:
        "Remove a node from the data model."
        try:
            [self.nodes.remove(x) for x in self.nodes if x.label == node_label]
        except ValueError:
            pass

    def remove_relationship(
        self,
        relationship_type: str,
        relationship_start_node_label: str,
        relationship_end_node_label: str,
    ) -> None:
        "Remove a relationship from the data model."
        pattern = _generate_relationship_pattern(
            relationship_start_node_label,
            relationship_type,
            relationship_end_node_label,
        )
        try:
            [
                self.relationships.remove(x)
                for x in self.relationships
                if x.pattern == pattern
            ]
        except ValueError:
            pass

    def _generate_mermaid_config_styling_str(self) -> str:
        "Generate the Mermaid configuration string for the data model."
        node_color_config = ""

        for idx, node in enumerate(self.nodes):
            node_color_config += f"classDef node_{idx}_color fill:{NODE_COLOR_PALETTE[idx % len(NODE_COLOR_PALETTE)][0]},stroke:{NODE_COLOR_PALETTE[idx % len(NODE_COLOR_PALETTE)][1]},stroke-width:3px,color:#000,font-size:12px\nclass {node.label} node_{idx}_color\n\n"

        return f"""
%% Styling 
{node_color_config}
        """

    def get_mermaid_config_str(self) -> str:
        "Get the Mermaid configuration string for the data model."
        mermaid_nodes = [n.get_mermaid_config_str() for n in self.nodes]
        mermaid_relationships = [r.get_mermaid_config_str() for r in self.relationships]
        mermaid_styling = self._generate_mermaid_config_styling_str()
        nodes_formatted = "\n".join(mermaid_nodes)
        relationships_formatted = "\n".join(mermaid_relationships)
        return f"""graph TD
%% Nodes
{nodes_formatted}

%% Relationships
{relationships_formatted}

{mermaid_styling}
"""

    @classmethod
    def from_arrows(cls, arrows_data_model_dict: dict[str, Any]) -> "DataModel":
        "Convert an Arrows Data Model to a Data Model."
        nodes = [Node.from_arrows(n) for n in arrows_data_model_dict["nodes"]]
        node_id_to_label_map = {
            n["id"]: n["labels"][0] for n in arrows_data_model_dict["nodes"]
        }
        relationships = [
            Relationship.from_arrows(r, node_id_to_label_map)
            for r in arrows_data_model_dict["relationships"]
        ]
        metadata = {
            "style": arrows_data_model_dict["style"],
        }
        return cls(nodes=nodes, relationships=relationships, metadata=metadata)

    def to_arrows_dict(self) -> dict[str, Any]:
        "Convert the data model to an Arrows Data Model Python dictionary."
        node_spacing: int = 200
        y_current = 0
        arrows_nodes = []
        for idx, n in enumerate(self.nodes):
            if (idx + 1) % 5 == 0:
                y_current -= 200
            arrows_nodes.append(
                n.to_arrows(
                    default_position={"x": node_spacing * (idx % 5), "y": y_current}
                )
            )
        arrows_relationships = [r.to_arrows() for r in self.relationships]
        return {
            "nodes": arrows_nodes,
            "relationships": arrows_relationships,
            "style": self.metadata.get("style", {}),
        }

    def to_arrows_json_str(self) -> str:
        "Convert the data model to an Arrows Data Model JSON string."
        return json.dumps(self.to_arrows_dict(), indent=2)

    def to_owl_turtle_str(self) -> str:
        """
        Convert the data model to an OWL Turtle string.

        This process is lossy since OWL does not support properties on ObjectProperties.

        This method creates an OWL ontology from the Neo4j data model:
        - Node labels become OWL Classes
        - Node properties become OWL DatatypeProperties with the node class as domain
        - Relationship types become OWL ObjectProperties with start/end nodes as domain/range
        - Relationship properties become OWL DatatypeProperties with the relationship as domain
        """
        # Create a new RDF graph
        g = Graph()

        # Define namespaces
        # Use a generic namespace for the ontology
        base_ns = Namespace("http://voc.neo4j.com/datamodel#")
        g.bind("", base_ns)
        g.bind("owl", OWL)
        g.bind("rdfs", RDFS)
        g.bind("xsd", XSD)

        # Create the ontology declaration
        ontology_uri = URIRef("http://voc.neo4j.com/datamodel")
        g.add((ontology_uri, RDF.type, OWL.Ontology))

        # Map Neo4j types to XSD types
        type_mapping = {
            "STRING": XSD.string,
            "INTEGER": XSD.integer,
            "FLOAT": XSD.float,
            "BOOLEAN": XSD.boolean,
            "DATE": XSD.date,
            "DATETIME": XSD.dateTime,
            "TIME": XSD.time,
            "DURATION": XSD.duration,
            "LONG": XSD.long,
            "DOUBLE": XSD.double,
        }

        # Process nodes -> OWL Classes
        for node in self.nodes:
            class_uri = base_ns[node.label]
            g.add((class_uri, RDF.type, OWL.Class))

            # Add key property as a datatype property
            if node.key_property:
                prop_uri = base_ns[node.key_property.name]
                g.add((prop_uri, RDF.type, OWL.DatatypeProperty))
                g.add((prop_uri, RDFS.domain, class_uri))
                xsd_type = type_mapping.get(node.key_property.type.upper(), XSD.string)
                g.add((prop_uri, RDFS.range, xsd_type))

            # Add other properties as datatype properties
            for prop in node.properties:
                prop_uri = base_ns[prop.name]
                g.add((prop_uri, RDF.type, OWL.DatatypeProperty))
                g.add((prop_uri, RDFS.domain, class_uri))
                xsd_type = type_mapping.get(prop.type.upper(), XSD.string)
                g.add((prop_uri, RDFS.range, xsd_type))

        # Process relationships -> OWL ObjectProperties
        for rel in self.relationships:
            rel_uri = base_ns[rel.type]
            g.add((rel_uri, RDF.type, OWL.ObjectProperty))
            g.add((rel_uri, RDFS.domain, base_ns[rel.start_node_label]))
            g.add((rel_uri, RDFS.range, base_ns[rel.end_node_label]))

            # relationships don't have properties in the OWL format.
            # This means translation to OWL is lossy.

        # Serialize to Turtle format
        return g.serialize(format="turtle")

    @classmethod
    def from_owl_turtle_str(cls, owl_turtle_str: str) -> "DataModel":
        """
        Convert an OWL Turtle string to a Neo4j Data Model.

        This process is lossy and some components of the ontology may be lost in the data model schema.

        This method parses an OWL ontology and creates a Neo4j data model:
        - OWL Classes become Node labels
        - OWL DatatypeProperties with Class domains become Node properties
        - OWL ObjectProperties become Relationships
        - Property domains and ranges are used to infer Node labels and types
        """
        # Parse the Turtle string
        g = Graph()
        g.parse(data=owl_turtle_str, format="turtle")

        # Map XSD types back to Neo4j types
        xsd_to_neo4j = {
            str(XSD.string): "STRING",
            str(XSD.integer): "INTEGER",
            str(XSD.float): "FLOAT",
            str(XSD.boolean): "BOOLEAN",
            str(XSD.date): "DATE",
            str(XSD.dateTime): "DATETIME",
            str(XSD.time): "TIME",
            str(XSD.duration): "DURATION",
            str(XSD.long): "LONG",
            str(XSD.double): "DOUBLE",
        }

        # Extract OWL Classes -> Nodes
        classes = set()
        for s in g.subjects(RDF.type, OWL.Class):
            classes.add(str(s).split("#")[-1].split("/")[-1])

        # Extract DatatypeProperties
        datatype_props = {}
        for prop in g.subjects(RDF.type, OWL.DatatypeProperty):
            prop_name = str(prop).split("#")[-1].split("/")[-1]
            domains = list(g.objects(prop, RDFS.domain))
            ranges = list(g.objects(prop, RDFS.range))

            domain_name = (
                str(domains[0]).split("#")[-1].split("/")[-1] if domains else None
            )
            range_type = (
                xsd_to_neo4j.get(str(ranges[0]), "STRING") if ranges else "STRING"
            )

            if domain_name:
                if domain_name not in datatype_props:
                    datatype_props[domain_name] = []
                datatype_props[domain_name].append(
                    {"name": prop_name, "type": range_type}
                )

        # Extract ObjectProperties -> Relationships
        object_props = []
        for prop in g.subjects(RDF.type, OWL.ObjectProperty):
            prop_name = str(prop).split("#")[-1].split("/")[-1]
            domains = list(g.objects(prop, RDFS.domain))
            ranges = list(g.objects(prop, RDFS.range))

            if domains and ranges:
                domain_name = str(domains[0]).split("#")[-1].split("/")[-1]
                range_name = str(ranges[0]).split("#")[-1].split("/")[-1]

                object_props.append(
                    {
                        "type": prop_name,
                        "start_node_label": domain_name,
                        "end_node_label": range_name,
                    }
                )

        # Create Nodes
        nodes = []
        for class_name in classes:
            props_for_class = datatype_props.get(class_name, [])

            # Use the first property as key property, or create a default one
            if props_for_class:
                key_prop = Property(
                    name=props_for_class[0]["name"], type=props_for_class[0]["type"]
                )
                other_props = [
                    Property(name=p["name"], type=p["type"])
                    for p in props_for_class[1:]
                ]
            else:
                # Create a default key property
                key_prop = Property(name=f"{class_name.lower()}Id", type="STRING")
                other_props = []

            nodes.append(
                Node(label=class_name, key_property=key_prop, properties=other_props)
            )

        # Create Relationships
        relationships = []
        for obj_prop in object_props:
            relationships.append(
                Relationship(
                    type=obj_prop["type"],
                    start_node_label=obj_prop["start_node_label"],
                    end_node_label=obj_prop["end_node_label"],
                )
            )

        return cls(nodes=nodes, relationships=relationships)

    def get_node_cypher_ingest_query_for_many_records(self, node_label: str) -> str:
        "Generate a Cypher query to ingest a list of Node records into a Neo4j database."
        node = self.nodes_dict[node_label]
        return node.get_cypher_ingest_query_for_many_records()

    def get_relationship_cypher_ingest_query_for_many_records(
        self,
        relationship_type: str,
        relationship_start_node_label: str,
        relationship_end_node_label: str,
    ) -> str:
        "Generate a Cypher query to ingest a list of Relationship records into a Neo4j database."
        pattern = _generate_relationship_pattern(
            relationship_start_node_label,
            relationship_type,
            relationship_end_node_label,
        )
        relationship = self.relationships_dict[pattern]
        start_node = self.nodes_dict[relationship.start_node_label]
        end_node = self.nodes_dict[relationship.end_node_label]
        return relationship.get_cypher_ingest_query_for_many_records(
            start_node.key_property.name, end_node.key_property.name
        )

    def get_cypher_constraints_query(self) -> list[str]:
        """
        Generate a list of Cypher queries to create constraints on the data model.
        This creates range indexes on the key properties of the nodes and relationships and enforces uniqueness and existence of the key properties.
        """
        node_queries = [n.get_cypher_constraint_query() + ";" for n in self.nodes]
        relationship_queries = [
            r.get_cypher_constraint_query() + ";"
            for r in self.relationships
            if r.key_property is not None
        ]
        return node_queries + relationship_queries

    def to_pydantic_model_str(self) -> str:
        """
        Convert the entire DataModel to a Pydantic models Python file string representation.

        This generates a complete Python file as a string containing:
        - Import statements for Pydantic
        - All Node models as Pydantic BaseModel classes
        - All Relationship models as Pydantic BaseModel classes

        Returns
        -------
        str
            A complete Python file string with all Pydantic model definitions.

        Examples
        --------
        >>> dm = DataModel(
        ...     nodes=[
        ...         Node(label="Person", key_property=Property(name="id", type="STRING")),
        ...         Node(label="Company", key_property=Property(name="companyId", type="STRING"))
        ...     ],
        ...     relationships=[
        ...         Relationship(
        ...             type="WORKS_FOR",
        ...             start_node_label="Person",
        ...             end_node_label="Company",
        ...             properties=[Property(name="startDate", type="DATE")]
        ...         )
        ...     ]
        ... )
        >>> print(dm.to_pydantic_model_str())
        from pydantic import BaseModel, Field
        from typing import ClassVar
        from datetime import date


        class Person(BaseModel):
            node_label: ClassVar[str] = "Person"

            id: str


        class Company(BaseModel):
            node_label: ClassVar[str] = "Company"

            companyId: str


        class WorksFor(BaseModel):
            relationship_type: ClassVar[str] = "WORKS_FOR"
            start_node_label: ClassVar[str] = "Person"
            end_node_label: ClassVar[str] = "Company"
            pattern: ClassVar[str] = "(Person)-[WORKS_FOR]->(Company)"

            start_node_Person_id: str
            end_node_Company_companyId: str
            startDate: datetime
        """

        # Generate Node models
        node_models = [node.to_pydantic_model_str() for node in self.nodes]

        # Generate Relationship models
        relationship_models = []
        for rel in self.relationships:
            start_node = self.nodes_dict[rel.start_node_label]
            end_node = self.nodes_dict[rel.end_node_label]
            rel_model = rel.to_pydantic_model_str(
                start_node.key_property, end_node.key_property
            )
            relationship_models.append(rel_model)

        # Combine all parts with double newlines between models
        all_models = node_models + relationship_models
        models_str = "\n\n\n".join(all_models) if all_models else ""

        # Construct Import statements
        imports_base = "from pydantic import BaseModel, Field"

        if (
            ": datetime" in models_str
            or ": time" in models_str
            or ": timedelta" in models_str
        ):
            imports_base += "\nfrom datetime import "
            datetime_imports = []
            if ": datetime" in models_str:
                datetime_imports.append("datetime")
            if ": time" in models_str:
                datetime_imports.append("time")
            if ": timedelta" in models_str:
                datetime_imports.append("timedelta")
            imports_base += ", ".join(datetime_imports)

        imports_base += "\nfrom typing import ClassVar"
        imports = f"{imports_base}"

        return f"{imports}\n\n\n{models_str}"

    def to_neo4j_graphrag_python_package_schema(self) -> dict[str, str]:
        """
        Convert a DataModel to a Neo4j Graphrag Python Package Data Model dictionary.

        Returns
        -------
        dict[str, str]
            The Neo4j Graphrag Python Package Data Model dictionary.
        """

        nodes = [n.to_neo4j_graphrag_python_package_node_dict() for n in self.nodes]
        relationships = [
            r.to_neo4j_graphrag_python_package_relationship_dict()
            for r in self.relationships
        ]
        patterns = [
            r.to_neo4j_graphrag_python_package_relationship_pattern()
            for r in self.relationships
        ]
        return {
            "schema": {
                "node_types": nodes,
                "relationship_types": relationships,
                "patterns": patterns,
            }
        }

    @classmethod
    def from_neo4j_graphrag_python_package_schema(
        cls, schema_dict: dict[str, Any]
    ) -> "DataModel":
        """
        Convert a Neo4j Graphrag Python Package schema dictionary to a DataModel.

        Parameters
        ----------
        schema_dict : dict[str, Any]
            The Neo4j Graphrag Python Package schema dictionary.

        Returns
        -------
        DataModel
            The DataModel object.

        Examples
        --------
        >>> schema = {"schema": {"node_types": [{"label": "Person", "description": "", "properties": [{"name": "id", "type": "STRING", "description": "", "required": True}]}], "relationship_types": [{"label": "KNOWS", "description": "", "properties": []}], "patterns": [("Person", "KNOWS", "Person")]}}
        >>> DataModel.from_neo4j_graphrag_python_package_schema(schema)
        DataModel(nodes=[Node(label='Person', key_property=Property(name='id', type='STRING'), properties=[])], relationships=[Relationship(type='KNOWS', start_node_label='Person', end_node_label='Person', properties=[])])
        """
        schema = schema_dict.get("schema") or schema_dict
        assert len(schema.keys()) == 3, (
            f"The schema must contain 'node_types', 'relationship_types' and 'patterns' keys, but got {schema.keys()}"
        )
        assert schema.get("node_types") is not None, (
            f"The schema must contain 'node_types' key, but got {schema.keys()}"
        )
        assert schema.get("relationship_types") is not None, (
            f"The schema must contain 'relationship_types' key, but got {schema.keys()}"
        )
        assert schema.get("patterns") is not None, (
            f"The schema must contain 'patterns' key, but got {schema.keys()}"
        )

        # Convert nodes
        nodes = [
            Node.from_neo4j_graphrag_python_package_node_dict(node_dict)
            for node_dict in schema.get("node_types", [])
        ]

        # Convert relationships using patterns to get start/end node labels
        patterns = schema.get("patterns", [])

        # Create a mapping from relationship type to its pattern
        relationship_pattern_map = {}
        for pattern in patterns:
            start_label, rel_type, end_label = pattern
            if rel_type not in relationship_pattern_map:
                relationship_pattern_map[rel_type] = []
            relationship_pattern_map[rel_type].append((start_label, end_label))

        # Convert relationships
        relationships = []
        for rel_dict in schema.get("relationship_types", []):
            rel_type = rel_dict["label"]
            # Get all patterns for this relationship type
            rel_patterns = relationship_pattern_map.get(rel_type, [])

            if not rel_patterns:
                raise ValueError(
                    f"No pattern found for relationship type {rel_type}. "
                    "The schema must include patterns for all relationships."
                )

            # Create a relationship for each pattern instance
            for start_label, end_label in rel_patterns:
                relationship = (
                    Relationship.from_neo4j_graphrag_python_package_relationship_dict(
                        rel_dict, start_label, end_label
                    )
                )
                relationships.append(relationship)

        return cls(nodes=nodes, relationships=relationships)
