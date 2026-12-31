"""Pure-Python Variable Font Named Instance Editor (FONT-609)."""
from __future__ import annotations

from dataclasses import dataclass

from aspose_font._exceptions import FontParseException
from aspose_font._font_base import Font
from aspose_font.ttf.tables.fvar import NamedInstance

__all__ = ["FvarInstanceEditor", "InstanceInfo"]


@dataclass(slots=True)
class InstanceInfo:
    """Inspector result for one named instance."""

    subfamily_name_id: int
    coordinates: dict[str, float]
    postscript_name_id: int | None
    instance_name: str | None


class FvarInstanceEditor:
    """Pure-Python Variable Font Named Instance Editor.

    Provides methods to list, add, update, and remove named instances
    in the fvar table, along with corresponding name table synchronization.
    """

    @staticmethod
    def list_instances(font: Font) -> list[InstanceInfo]:
        """List all named instances with metadata.

        Args:
            font: Font instance (TtfFont or CffFont with fvar support)

        Returns:
            List of InstanceInfo objects

        Raises:
            FontParseException: If font is not variable (no fvar table)
        """
        if not hasattr(font, "ttf_tables"):
            raise FontParseException("Font is not variable (no fvar table)")

        fvar = getattr(font.ttf_tables, "fvar", None)

        if fvar is None:
            raise FontParseException("Font is not variable (no fvar table)")

        name_table = font.ttf_tables.name

        instances: list[InstanceInfo] = []
        for inst in fvar.instances:
            instance_name = name_table.best_name(inst.name_id, preferred_languages=("en",))
            instances.append(
                InstanceInfo(
                    subfamily_name_id=inst.name_id,
                    coordinates=inst.coordinates.copy(),
                    postscript_name_id=inst.postscript_name_id,
                    instance_name=instance_name,
                )
            )

        return instances

    @staticmethod
    def upsert_instance(
        font: Font,
        name: str,
        coordinates: dict[str, float],
    ) -> None:
        """Add or update a named instance in fvar.

        Args:
            font: Font instance
            name: Instance name (used to search for existing instance by name_id)
            coordinates: Axis tag -> coordinate mapping. Missing axes use default value.

        Raises:
            FontParseException: If font is not variable (no fvar table)
            ValueError: If coordinate exceeds axis bounds
        """
        if not hasattr(font, "ttf_tables"):
            raise FontParseException("Font is not variable (no fvar table)")

        fvar = getattr(font.ttf_tables, "fvar", None)

        if fvar is None:
            raise FontParseException("Font is not variable (no fvar table)")

        name_table = font.ttf_tables.name

        axes = {ax.tag: ax for ax in fvar.axes}

        for axis_tag, coord in coordinates.items():
            ax = axes.get(axis_tag)
            if ax is None:
                raise ValueError(f"Axis '{axis_tag}' not defined in fvar")
            if coord < ax.min_value or coord > ax.max_value:
                raise ValueError(
                    f"Coordinate {coord} for axis '{axis_tag}' exceeds bounds "
                    f"[{ax.min_value}, {ax.max_value}]"
                )

        target_instance = None
        target_name_id = None

        for inst in fvar.instances:
            inst_name = name_table.get(inst.name_id)
            if inst_name == name:
                target_instance = inst
                target_name_id = inst.name_id
                break

        if target_instance is None:
            if fvar.instances:
                target_name_id = max(inst.name_id for inst in fvar.instances) + 1
            else:
                target_name_id = 256

        new_coordinates = {
            tag: coordinates.get(tag, axes[tag].default_value) for tag in axes
        }

        new_instance = NamedInstance(
            name_id=target_name_id,
            coordinates=new_coordinates,
            postscript_name_id=None,
        )

        if target_instance is not None:
            idx = fvar.instances.index(target_instance)
            fvar.instances[idx] = new_instance
        else:
            fvar.instances.append(new_instance)

        name_table.replace_name(target_name_id, name)

    @staticmethod
    def remove_instance(font: Font, name: str) -> None:
        """Remove named instance from fvar and clean up name table entries.

        Args:
            font: Font instance
            name: Instance name to remove

        Raises:
            FontParseException: If font is not variable (no fvar table)
            ValueError: If instance with given name not found
        """
        if not hasattr(font, "ttf_tables"):
            raise FontParseException("Font is not variable (no fvar table)")

        fvar = getattr(font.ttf_tables, "fvar", None)

        if fvar is None:
            raise FontParseException("Font is not variable (no fvar table)")

        name_table = font.ttf_tables.name

        target_name_id = None
        for inst in fvar.instances:
            inst_name = name_table.get(inst.name_id)
            if inst_name == name:
                target_name_id = inst.name_id
                break

        if target_name_id is None:
            raise ValueError(f"Instance '{name}' not found in fvar")

        fvar.instances = [inst for inst in fvar.instances if inst.name_id != target_name_id]

        name_table.remove_name_ids([target_name_id])
