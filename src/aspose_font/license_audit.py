"""OS/2 fsType licensing and embedding rights analyzer."""

from __future__ import annotations


class FsTypeAnalysis:
    """Result of fsType analysis.

    Attributes:
        installable: Font can be installed permanently (bit 0 clear)
        restricted: Font installation is restricted (bit 1 clear)
        preview_print: Font can be previewed/print embedded (bit 2 clear)
        editable: Font can be edited (bit 3 clear)
    """

    def __init__(
        self,
        installable: bool,
        restricted: bool,
        preview_print: bool,
        editable: bool,
    ) -> None:
        self.installable = installable
        self.restricted = restricted
        self.preview_print = preview_print
        self.editable = editable

    def to_dict(self) -> dict[str, bool]:
        """Return analysis as dictionary.

        Returns:
            Dictionary with boolean keys: installable, restricted, preview_print, editable
        """
        return {
            "installable": self.installable,
            "restricted": self.restricted,
            "preview_print": self.preview_print,
            "editable": self.editable,
        }


class FsTypeAnalyzer:
    """Analyzer for OS/2 fsType licensing and embedding rights.

    According to OpenType specification, the fsType field is a 16-bit bitmask where
    bits 0-3 control embedding licensing permissions. Clear bits (0) indicate permissions
    are granted, while set bits (1) indicate restrictions.

    See: https://learn.microsoft.com/en-us/typography/opentype/spec/os2#fstype

    Args:
        os2: OS/2 table instance with fs_type attribute (16-bit unsigned integer)
    """

    def __init__(self, os2: object) -> None:
        if not hasattr(os2, "fs_type"):
            raise ValueError("OS/2 object must have 'fs_type' attribute")
        self._os2 = os2

    def analyze_fs_type(self) -> dict[str, bool]:
        """Analyze fsType and return licensing permissions.

        Returns:
            Dictionary with boolean keys:
            - installable: Font can be installed permanently
            - restricted: Font can be embedded but not modified
            - preview_print: Font can be embedded for preview/print
            - editable: Font can be embedded and edited

        The interpretation follows OpenType spec where clear bits (0) indicate
        permissions are granted:
        - Bit 0 (0x0001): Reserved, must be 0 for installable
        - Bit 1 (0x0002): Reserved, must be 0 for restricted embedding
        - Bit 2 (0x0004): Reserved, must be 0 for preview/print embedding
        - Bit 3 (0x0008): Reserved, must be 0 for editable embedding
        """
        fs_type = self._os2.fs_type

        installable = (fs_type & 0x0001) == 0
        restricted = (fs_type & 0x0002) == 0
        preview_print = (fs_type & 0x0004) == 0
        editable = (fs_type & 0x0008) == 0

        return {
            "installable": installable,
            "restricted": restricted,
            "preview_print": preview_print,
            "editable": editable,
        }
