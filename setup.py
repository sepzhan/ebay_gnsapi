from setuptools import find_packages, setup

setup(
    name="gns_api",
    version="1.1.22",
    author="cwang14",
    author_email="cwang14@ebay.com",
    url="https://github.corp.ebay.com/OCIO-GNS/gns_api/",
    description="api of SmartIT and ClearPass for ebay ITSS devops team",
    install_requires=[
        "retry>=0.9.2",
        "python-ldap>=3.4.3",
        "urllib3==1.25.11",
        "lxml==4.9.3",
        "pymongo==4.0.1",
        "mongomock==4.0.0",
        "tlslite-ng==0.8.2",
        "oauth2==1.9.0.post1",
    ],
    packages=find_packages(),
    # include_package_data=True,
    # package_data={
    #     "gns_api": ["keys/*.pcks8"],
    # },
    python_requires=">=3.6",
)
