"""Konumlama ve gezinme: köprü + AMCL + Nav2.

    ros2 launch depogoz_ros gezinme.launch.py api_key:=dg_...
    ros2 launch depogoz_ros gezinme.launch.py api_key:=dg_... harita:=/home/kullanici/depogoz-veri/harita.yaml

`harita` verilmezse arayüzde girilen depo düzeninden üretilen harita kullanılır (köprü
yayınlar). Verilirse slam_toolbox ile çıkarılıp kaydedilmiş harita yüklenir; gerçek depoda
önerilen budur, çünkü gerçek raflar düzendeki gibi dolu dikdörtgen değildir.
"""

import os

from ament_index_python.packages import get_package_share_directory
from depogoz_ros.launch_common import bridge_arguments, bridge_node
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node

NAV_NODES = ["amcl", "controller_server", "planner_server", "behavior_server", "bt_navigator"]


def generate_launch_description() -> LaunchDescription:
    share = get_package_share_directory("depogoz_ros")
    params = LaunchConfiguration("params_file")
    harita = LaunchConfiguration("harita")
    has_map = PythonExpression(["'", harita, "' != ''"])
    no_map = PythonExpression(["'", harita, "' == ''"])
    bt_xml = os.path.join(share, "config", "gezinme_bt.xml")

    def nav(package: str, executable: str, name: str, extra=None) -> Node:
        return Node(
            package=package,
            executable=executable,
            name=name,
            output="screen",
            parameters=[params, extra or {}],
        )

    def manager(nodes: list, condition) -> Node:
        return Node(
            package="nav2_lifecycle_manager",
            executable="lifecycle_manager",
            name="lifecycle_manager",
            output="screen",
            parameters=[{"autostart": True, "bond_timeout": 4.0, "node_names": nodes}],
            condition=condition,
        )

    return LaunchDescription(
        [
            *bridge_arguments(),
            DeclareLaunchArgument(
                "harita",
                default_value="",
                description="Kaydedilmiş haritanın .yaml dosyası; boşsa depo düzeninden harita",
            ),
            DeclareLaunchArgument(
                "params_file",
                default_value=os.path.join(share, "config", "nav2.yaml"),
                description="AMCL ve Nav2 ayarları",
            ),
            bridge_node(no_map),  # harita dosyası verilmediyse haritayı köprü yayınlar
            Node(
                package="nav2_map_server",
                executable="map_server",
                name="map_server",
                output="screen",
                parameters=[params, {"yaml_filename": harita}],
                condition=IfCondition(has_map),
            ),
            nav("nav2_amcl", "amcl", "amcl"),
            nav("nav2_controller", "controller_server", "controller_server"),
            nav("nav2_planner", "planner_server", "planner_server"),
            nav("nav2_behaviors", "behavior_server", "behavior_server"),
            nav(
                "nav2_bt_navigator",
                "bt_navigator",
                "bt_navigator",
                # İkinci ağaç (birden çok hedeften geçme) kullanılmıyor; ama Nav2'nin varsayılanı
                # geri çekilme (BackUp) ister ve o davranış bizde bilerek yok.
                {"default_nav_to_pose_bt_xml": bt_xml, "default_nav_through_poses_bt_xml": bt_xml},
            ),
            manager(["map_server", *NAV_NODES], IfCondition(has_map)),
            manager(NAV_NODES, UnlessCondition(has_map)),
        ]
    )
