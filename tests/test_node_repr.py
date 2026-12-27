from nodnod import Node


class TestNodeRepr:
    def test_node_repr(self):
        class TestNode(Node, abstract=True):
            __dependencies__ = set()
            __injections__ = set()

        TestNode.__type__ = TestNode

        node = TestNode()
        repr_str = repr(node)
        assert "`TestNode`" in repr_str
        assert "<node" in repr_str
