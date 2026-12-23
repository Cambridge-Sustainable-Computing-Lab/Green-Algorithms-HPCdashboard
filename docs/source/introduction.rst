Introduction
============

The Green Algorithms Dashboard is a user-facing tool that helps to make the environmental impacts of high performance 
computing (HPC) workloads visible. By connecting to workload managers such as SLURM, the dashboard 
automatically captures job-level information and translates it into meaningful insights like 
energy use and GHG emissions using the `Green Algorithms <https://doi.org/10.1002/advs.202100707>`_ methodology.

It combines a data collection backend, a PostgreSQL database, and a Grafana server that queries the database 
and visualises the results. 

Among other things, this documentation provides instructions for the setup and configuration of the dashboard 
on HPC systems. Follow along and you will have:

* A running Grafana server with Green Algorithms dashboard configured
* User accounts set up for your team
* A PostgreSQL database populated with your HPC usage data

System components
-----------------

The dashboard has three components:

* **Backend**: queries the HPC scheduler (SLURM via ``sacct``), aggregates
  usage per user per day, and estimates energy use and carbon footprint.
* **Database**: a PostgreSQL database that stores processed usage data.
* **Frontend**: a Grafana server that queries the database and displays
  interactive graphs and charts.

The backend processes SLURM job logs and cluster information. For UK-based
clusters, the dashboard can use real-time carbon intensity data from the
Carbon Intensity API. Data is processed and stored locally on the HPC system.

Who is it for?
--------------

The dashboard is intended for users of research computing infrastructure,
including researchers running computational workloads. System administrators
and research software engineers play a key role in installing, configuring,
and maintaining it on HPC systems.

Key features
------------

* Open-source 
* Multi-level data aggregation across users, groups, departments, and institutions
* Cluster-informed emissions estimation built into the system
* Real-time carbon intensity via the Carbon Intensity API (for UK-based clusters only)
* Grafana-based dashboard with interactive visualisations and plots
* Visibility into carbon emissions from failed jobs
* Data processed and stored locally on the HPC system for privacy and control
