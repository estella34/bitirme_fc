"""Yalnız köprü: sunucunun LiDAR'ını ve odometrisini ROS 2'ye taşır (/scan, /odom, tf).

    ros2 launch depogoz_ros kopru.launch.py api_key:=dg_...
"""

from depogoz_ros.launch_common import bridge_arguments, bridge_node
from launch import LaunchDescription


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription([*bridge_arguments(), bridge_node(False)])
