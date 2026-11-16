from glob import glob

from setuptools import setup

package_name = "depogoz_ros"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/config", glob("config/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="DepoGöz ekibi",
    maintainer_email="depogoz@example.invalid",
    description="DepoGöz sunucusu ile ROS 2 (AMCL, Nav2, slam_toolbox) arasındaki köprü",
    license="Apache-2.0",
    entry_points={"console_scripts": ["kopru = depogoz_ros.bridge:main"]},
)
