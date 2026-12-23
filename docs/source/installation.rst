Installation
============

This page describes the prerequisites and installation steps for the Green Algorithms HPC Dashboard. 
Before installing, prepare the configuration files described in ``configuration/README-CONFIG.md``.
  
Prerequisites
-------------

Python environment
^^^^^^^^^^^^^^^^^^

The first step is to set up a Python environment; we recommend using `Miniforge <https://conda-forge.org/download/>`_
to set up the environment. Refer to the `Miniforge GitHub repository <https://github.com/conda-forge/miniforge>`_
for instructions on how to install Miniforge for your platform.

.. note::
   We recommend using the Python version (3.14) but the dashboard is compatible from Python 3.9 onwards 
   depending on what version is available in your environment. Please note that  Python 3.9 and 3.10 are 
   now deprecated, more info on Python versions `here <https://devguide.python.org/versions/>`_.

Create and activate the new Python environment with:

.. code-block:: console

   conda create -n py314 python=3.14 -c conda-forge
   conda activate py314

This environment is where you will install the `ga_dashboard` package and its dependencies in the next step.

Python packages and dependencies
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Download the source code from the 
`latest release <https://github.com/Cambridge-Sustainable-Computing-Lab/Green-Algorithms-HPCdashboard/releases>`_ 
and extract it.
Install the ``ga_dashboard`` Python package and dependencies using Poetry in your conda environment.

1. Run the following command in the top-level directory of the ``GA4HPCdashboard`` directory
   (i.e. one level above the ``ga_dashboard`` directory):

   .. code-block:: console

      $ poetry install

2. Run the following command to install the ``ga_dashboard`` software package:

   .. code-block:: console

      $ python -m pip install .

   The period character at the end is required. This installs the ``ga_dashboard`` package
   on your local machine.

   If you want to be able to edit the package and use the edited version, install it in
   editable mode with the ``-e`` option:

   .. code-block:: console

      $ python -m pip install -e .

PostgreSQL Database
^^^^^^^^^^^^^^^^^^^
Install PostgreSQL locally or have access to a PostgreSQL server.

It is assumed that the operating system used to run the dashboard will be a flavour of UNIX/Linux. However, 
if you want to run it on a Mac, we suggest you use the relevant 
`Enterprise DB installer <https://www.enterprisedb.com/downloads/postgres-postgresql-downloads>`_ to start with. 
Regardless, follow the instructions for your system.

.. note:: 
   These instructions assume PostgreSQL is installed on the same machine as the dashboard and Grafana. 
   If your setup requires PostgreSQL to be hosted on a separate server, you may need a version of PostgreSQL compiled 
   with SSH support.


Choose a username and password for the PostgreSQL admin user (conventionally ``postgres``). 
The instructions below assume ``postgres`` as the admin username.

.. important::
   Do not store the admin password in a file. If you forget it, follow 
   `these steps <https://stackoverflow.com/questions/14588212/postgresql-resetting-password-of-postgresql-on-ubuntu>`_ 
   to reset it.

.. note::
   Dashboard users should be granted only SELECT privileges on the database.

Finally, check that your ``$PATH`` allows you to access the ``psql`` utility.

Grafana
^^^^^^^

Install the 
`self-managed Grafana Enterprise edition <https://grafana.com/grafana/download?pg=get&plcmt=selfmanaged-box1-cta1>`_
By default, the superuser credentials are id: ``admin``, password: ``admin``. 
Change the default password to make your set-up more secure.

Prepare configuration files
---------------------------

Before running the dashboard, you will need to prepare three configuration files:

#. **Scripts configuration file** (``config.yaml``): Master configuration supporting
   GA Dashboard installation and daily run scripts.
#. **Cluster information file** (``cluster_info.yaml``): HPC cluster information
   specifying its hardware profile, PUE, postcode, and other cluster settings.
#. **Dashboard users file** (``user_list.csv``): List of users who will have access to
   the GA Dashboard.

Templates and examples are provided in ``configuration/templates/`` and
``configuration/examples/``. See ``configuration/README-CONFIG.md`` for
configuration details.

Run the installation script
---------------------------

Run the following command from the top-level project directory, replacing the
placeholder with the path to your configuration file:

.. code-block:: console

   python scripts/install_GAdashboard.py --config <your_config_file.yaml>

You might be prompted to enter PostgreSQL and Grafana admin passwords.

The script creates an empty PostgreSQL database, adds the dashboard users to
the database, and configures Grafana with the database as a data source, a
``Green Algorithms`` folder and dashboards, and dashboard users and folder
permissions. 

If the script completes without errors, the installation was successful. If you re-run the script, 
you may see `WARNING` messages about existing resources (e.g. teams or users already in Grafana), 
these are expected and can be ignored.