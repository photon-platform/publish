"""Image processing and directive registration."""

from typing import Any, Dict

from .directive import (
    PictureDirective,
    depart_picture_caption_node,
    depart_picture_node,
    picture_caption_node,
    picture_node,
    prepare_inline_svg,
    visit_picture_caption_node,
    visit_picture_node,
)


def setup(app: Any) -> dict[str, Any]:
    """Register directives and nodes.

    Args:
        app: The Sphinx application instance.

    Returns:
        Extension metadata.

    """
    app.add_node(
        picture_node,
        html=(visit_picture_node, depart_picture_node),
        epub=(visit_picture_node, depart_picture_node),
        override=True,
    )
    app.add_node(
        picture_caption_node,
        html=(visit_picture_caption_node, depart_picture_caption_node),
        epub=(visit_picture_caption_node, depart_picture_caption_node),
        override=True,
    )
    app.add_directive('picture', PictureDirective, override=True)
    return {
        'version': '0.1',
        'parallel_read_safe': True,
        'parallel_write_safe': True,
    }
