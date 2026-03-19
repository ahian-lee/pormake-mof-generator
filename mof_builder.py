#!/usr/bin/env python3
"""
MOF Builder - 基于 Pormake 的简单 MOF 组装工具

Usage:
    # 单个 MOF
    python mof_builder.py --edge edge.xyz --node N125 --topology acs

    # 批量生成（遍历 edges 目录下所有 xyz 文件）
    python mof_builder.py --edge-dir ./edges --node N125 --topology acs

    # 智能匹配（自动尝试多种组合）
    python mof_builder.py --edge-dir ./edges --smart
"""

import os
import sys
import argparse
from pathlib import Path

import pormake as pm
from pymatgen.core import Structure


def build_mof(edge_path: str, node: str, topology: str, output_dir: str = "./output") -> bool:
    """
    组装单个 MOF

    Args:
        edge_path: Edge XYZ 文件路径
        node: Node 名称 (如 N125, N17)
        topology: Topology 名称 (如 acs, nbo, pcu)
        output_dir: 输出目录

    Returns:
        bool: 是否成功
    """
    edge_path = Path(edge_path)
    edge_name = edge_path.stem

    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    cif_file = f"{topology}_{node}_{edge_name}.cif"
    cif_path = os.path.join(output_dir, cif_file)

    try:
        # 加载组件
        db = pm.Database()
        edge_bb = pm.BuildingBlock(str(edge_path))
        node_bb = db.get_bb(node)
        topo = db.get_topo(topology)

        # 检查 RMSD
        topo_0 = topo.unique_local_structures[0]
        locator = pm.Locator()
        rmsd = locator.calculate_rmsd(topo_0, node_bb)

        if rmsd >= 0.3:
            print(f"  ✗ {topology}/{node}: RMSD {rmsd:.4f} too high")
            return False

        # 构建 MOF
        builder = pm.Builder()
        mof = builder.build_by_type(
            topology=topo,
            node_bbs={0: node_bb},
            edge_bbs={(0, 0): edge_bb}
        )

        # 保存
        mof.write_cif(cif_path)

        # 验证
        struct = Structure.from_file(cif_path)
        print(f"  ✓ {cif_file}: {len(struct)} atoms (RMSD: {rmsd:.4f})")
        return True

    except Exception as e:
        print(f"  ✗ {topology}/{node}: {str(e)[:50]}")
        return False


def smart_build(edge_dir: str, output_dir: str = "./output"):
    """
    智能模式：为每个 edge 尝试多种组合，直到成功
    """
    # 优先级排序的组合列表
    combos = [
        ("acs", "N125"),
        ("nbo", "N17"),
        ("nbo", "N100"),
        ("srs", "N125"),
        ("nbo", "N101"),
        ("pcu", "N101"),
    ]

    edge_files = sorted(Path(edge_dir).glob("*.xyz"))
    print(f"Found {len(edge_files)} edge files")
    print(f"Trying combinations: {[f'{t}/{n}' for t, n in combos]}\n")

    success_count = 0

    for i, edge_file in enumerate(edge_files, 1):
        edge_name = edge_file.stem
        print(f"[{i}/{len(edge_files)}] {edge_name}:")

        built = False
        for topo, node in combos:
            if build_mof(str(edge_file), node, topo, output_dir):
                success_count += 1
                built = True
                break

        if not built:
            print(f"    All combinations failed")

    print(f"\n{'='*50}")
    print(f"Done! Success: {success_count}/{len(edge_files)}")
    print(f"Output: {output_dir}")


def main():
    parser = argparse.ArgumentParser(
        description="Build MOFs from edges, nodes and topologies",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python mof_builder.py --edge edge.xyz
    python mof_builder.py --edge edge.xyz --node N17 --topology nbo
    python mof_builder.py --edge-dir ./edges --node N125 --topology acs
    python mof_builder.py --edge-dir ./edges --smart
        """
    )

    parser.add_argument("--edge", help="Single edge XYZ file")
    parser.add_argument("--edge-dir", help="Directory with edge XYZ files")
    parser.add_argument("--node", default="N125", help="Node name (default: N125)")
    parser.add_argument("--topology", default="acs", help="Topology name (default: acs)")
    parser.add_argument("--output", default="./output", help="Output directory")
    parser.add_argument("--smart", action="store_true", help="Smart mode: try multiple combos")

    args = parser.parse_args()

    # 检查参数
    if not args.edge and not args.edge_dir:
        parser.error("Please specify --edge or --edge-dir")

    # 单文件模式
    if args.edge:
        print(f"Building MOF: {args.edge}")
        print(f"  Node: {args.node}, Topology: {args.topology}\n")

        if build_mof(args.edge, args.node, args.topology, args.output):
            print(f"\nSuccess! CIF saved to {args.output}")
        else:
            print(f"\nFailed!")
            sys.exit(1)

    # 批量模式
    elif args.smart:
        smart_build(args.edge_dir, args.output)

    else:
        # 批量单组合模式
        edge_files = sorted(Path(args.edge_dir).glob("*.xyz"))
        print(f"Building MOFs from {len(edge_files)} edges")
        print(f"  Node: {args.node}, Topology: {args.topology}\n")

        success = 0
        for edge_file in edge_files:
            if build_mof(str(edge_file), args.node, args.topology, args.output):
                success += 1

        print(f"\n{'='*50}")
        print(f"Done! Success: {success}/{len(edge_files)}")


if __name__ == "__main__":
    main()
