"""Harita çıkarma: köprü + slam_toolbox.

Robotu arayüzden (Sürüş ve görev) elle, yavaşça bütün koridorlarda gezdirin. Bitince haritayı
kaydedin:

    ros2 run nav2_map_server map_saver_cli -f ~/depogoz-veri/harita

Sonra gezinmeyi bu haritayla başlatın: gezinme.launch.py harita:=~/depogoz-veri/harita.yaml
"""

import os

from ament_index_python.packages import get_package_share_directory
from depogoz_ros.launch_common import bridge_arguments, bridge_node
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    config = os.path.join(get_package_share_directory("depogoz_ros"), "config", "slam.yaml")
    slam = Node(
        package="slam_toolbox",
        executable="async_slam_toolbox_node",
        name="slam_toolbox",
        output="screen",
        parameters=[config],
    )
    return LaunchDescription([*bridge_arguments(), bridge_node(False), slam])
