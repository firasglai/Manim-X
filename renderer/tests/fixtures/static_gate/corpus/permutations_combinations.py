from manim import *


class PermutationsCombinations(Scene):
    def construct(self):
        self.camera.background_color = "#1a1a2e"

        # ── Phase 1: Introduction ─────────────────────────────────────────────
        title = Text("Permutations vs Combinations", font_size=40,
                     color=WHITE).to_edge(UP)
        question = Text('Choose 2 items from {A, B, C}', font_size=30,
                        color=YELLOW).next_to(title, DOWN, buff=0.3)
        self.play(Write(title), run_time=1.5)
        self.play(Write(question), run_time=1.5)
        self.wait(1)
        self.play(FadeOut(question))

        # ── Phase 2: Build Tree Diagram ───────────────────────────────────────
        # Root node
        def make_node(label, color=WHITE, font_size=28, radius=0.32):
            circle = Circle(radius=radius, color=color, stroke_width=2)
            text = Text(label, font_size=font_size, color=color)
            return VGroup(circle, text)

        root = make_node("", color=GRAY)
        root.move_to(UP * 2.2)

        # First level: A, B, C
        first_labels = ["A", "B", "C"]
        first_positions = [UP * 0.6 + LEFT * 3.5,
                           UP * 0.6,
                           UP * 0.6 + RIGHT * 3.5]
        first_nodes = VGroup()
        first_edges = VGroup()

        for i, (lbl, pos) in enumerate(zip(first_labels, first_positions)):
            node = make_node(lbl, color=BLUE_B)
            node.move_to(pos)
            first_nodes.add(node)
            edge = Line(root.get_bottom() + DOWN * 0.05,
                        node.get_top() + UP * 0.05,
                        color=GRAY, stroke_width=1.5)
            first_edges.add(edge)

        self.play(FadeIn(root), run_time=0.5)
        self.play(Create(first_edges), FadeIn(first_nodes), run_time=2)
        self.wait(0.5)

        # Second level: branches from each first-level node
        # A → B, C;  B → A, C;  C → A, B
        second_data = [
            ("A", ["B", "C"], first_positions[0]),
            ("B", ["A", "C"], first_positions[1]),
            ("C", ["A", "B"], first_positions[2]),
        ]
        outcome_labels = ["AB", "AC", "BA", "BC", "CA", "CB"]
        leaf_y = -1.2
        leaf_xs = [-4.5, -2.5, -1.2, 0.8, 2.1, 4.1]

        second_nodes = VGroup()
        second_edges = VGroup()
        leaf_nodes = VGroup()

        idx = 0
        for parent_lbl, children, parent_pos in second_data:
            for child_lbl in children:
                pos = [leaf_xs[idx], leaf_y, 0]
                node = make_node(child_lbl, color=GREEN, font_size=26)
                node.move_to(pos)
                second_nodes.add(node)

                edge = Line(
                    np.array(parent_pos) + DOWN * 0.35,
                    np.array(pos) + UP * 0.35,
                    color=GRAY, stroke_width=1.5
                )
                second_edges.add(edge)

                # Outcome label below leaf
                out_lbl = Text(outcome_labels[idx], font_size=22, color=GREEN)
                out_lbl.next_to(node, DOWN, buff=0.2)
                leaf_nodes.add(out_lbl)
                idx += 1

        self.play(Create(second_edges), run_time=1.5)
        self.play(FadeIn(second_nodes), run_time=1.5)
        self.play(Write(leaf_nodes), run_time=2)
        self.wait(0.5)

        # ── Phase 3: Permutations ─────────────────────────────────────────────
        perm_title = Text("Permutations (order matters)", font_size=26,
                          color=GREEN).next_to(title, DOWN, buff=0.1)
        self.play(Write(perm_title), run_time=1)

        perm_formula = MathTex(
            r"P(n,r) = \frac{n!}{(n-r)!}",
            font_size=34, color=GREEN
        ).to_corner(DL).shift(UP * 1.2 + RIGHT * 0.5)
        perm_sub = MathTex(
            r"P(3,2) = \frac{3!}{1!} = 6",
            font_size=30, color=GREEN
        ).next_to(perm_formula, DOWN, buff=0.25)

        self.play(Write(perm_formula), run_time=1.5)
        self.play(Write(perm_sub), run_time=1.5)

        # Highlight all 6 outcomes
        highlight_box = SurroundingRectangle(leaf_nodes, color=GREEN, buff=0.1)
        count_lbl = MathTex(r"6 \text{ permutations}", font_size=28,
                             color=GREEN).next_to(highlight_box, UP, buff=0.2)
        self.play(Create(highlight_box), Write(count_lbl), run_time=1.5)
        self.wait(1.5)
        self.play(FadeOut(highlight_box), FadeOut(count_lbl), FadeOut(perm_title))

        # ── Phase 4: Collapse to Combinations ────────────────────────────────
        combo_title = Text("Combinations (order doesn't matter)", font_size=26,
                           color=BLUE).next_to(title, DOWN, buff=0.1)
        self.play(Write(combo_title), run_time=1)

        # duplicate pairs: (AB,BA), (AC,CA), (BC,CB) — indices 0&2, 1&4, 3&5 in leaf_nodes
        # leaf_nodes order: AB(0), AC(1), BA(2), BC(3), CA(4), CB(5)
        duplicate_indices = [2, 4, 5]   # BA, CA, CB are duplicates of AB, AC, BC
        unique_indices = [0, 1, 3]      # AB, AC, BC

        # Mark duplicates with cross-out
        cross_outs = VGroup()
        for di in duplicate_indices:
            dup = leaf_nodes[di]
            cross = Line(
                dup.get_corner(UL), dup.get_corner(DR),
                color=RED, stroke_width=3
            )
            cross_outs.add(cross)

        self.play(Create(cross_outs), run_time=1.5)

        # Color duplicates red
        for di in duplicate_indices:
            self.play(leaf_nodes[di].animate.set_color(RED), run_time=0.3)

        self.wait(0.5)

        # Fade out duplicates
        dup_group = VGroup(*[leaf_nodes[i] for i in duplicate_indices])
        dup_second = VGroup(*[second_nodes[i] for i in duplicate_indices])
        self.play(
            FadeOut(dup_group),
            FadeOut(dup_second),
            FadeOut(cross_outs),
            run_time=1.5
        )

        # Highlight remaining unique combos
        unique_lbl = VGroup(*[leaf_nodes[i] for i in unique_indices])
        u_box = SurroundingRectangle(unique_lbl, color=BLUE, buff=0.1)
        u_count = MathTex(r"3 \text{ combinations}", font_size=28,
                          color=BLUE).next_to(u_box, UP, buff=0.2)
        self.play(Create(u_box), Write(u_count), run_time=1.5)
        self.wait(1.5)
        self.play(FadeOut(u_box), FadeOut(u_count), FadeOut(combo_title))

        # ── Phase 5: Formula display ──────────────────────────────────────────
        combo_formula = MathTex(
            r"C(n,r) = \frac{n!}{r!\,(n-r)!}",
            font_size=34, color=BLUE
        ).to_corner(DR).shift(UP * 1.2 + LEFT * 0.5)
        combo_sub = MathTex(
            r"C(3,2) = \frac{3!}{2!\,1!} = 3",
            font_size=30, color=BLUE
        ).next_to(combo_formula, DOWN, buff=0.25)

        self.play(Write(combo_formula), Write(combo_sub), run_time=2)
        self.wait(1.5)

        # ── Phase 6: Summary insight ──────────────────────────────────────────
        insight = MathTex(
            r"C(n,r) = \frac{P(n,r)}{r!}",
            font_size=36, color=YELLOW
        ).to_edge(DOWN).shift(UP * 0.5)
        insight_text = Text("Divide permutations by r! to remove duplicates",
                            font_size=22, color=YELLOW).next_to(insight, DOWN, buff=0.2)

        self.play(Write(insight), run_time=2)
        self.play(Write(insight_text), run_time=1.5)
        self.wait(4)

        self.play(FadeOut(VGroup(
            title, root, first_nodes, first_edges, second_nodes, second_edges,
            leaf_nodes, perm_formula, perm_sub, combo_formula, combo_sub,
            insight, insight_text
        )))
        self.wait(0.5)
