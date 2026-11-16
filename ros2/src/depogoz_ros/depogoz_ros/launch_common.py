"""Başlatıcıların ortak parçaları: köprü düğümü ve argümanları."""

from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def bridge_arguments() -> list:
    return [
        DeclareLaunchArgument(
            "server_url", default_value="http://127.0.0.1:8000", description="DepoGöz sunucusu"
        ),
        DeclareLaunchArgument(
            "api_key",
            default_value="",
            description="Operatör yetkili API anahtarı (boşsa DEPOGOZ_API_KEY ortam değişkeni)",
        ),
    ]


def bridge_node(publish_map) -> Node:
    """`publish_map`: depo düzeninden üretilen haritayı köprü yayınlasın mı (bool ya da
    başlatıcı ifadesi)."""
    return Node(
        package="depogoz_ros",
        executable="kopru",
        name="depogoz_bridge",
        output="screen",
        parameters=[
            {
                "server_url": LaunchConfiguration("server_url"),
                "api_key": ParameterValue(LaunchConfiguration("api_key"), value_type=str),
                "publish_map": ParameterValue(publish_map, value_type=bool),
            }
        ],
    )
