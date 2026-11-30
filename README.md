# Industrial project course 2026

As part of our course work, this repository contains a desktop application developed for processing, analysing, and visualizing measurement data collected using a medical device designed to support the safe and efficient identification of cancer tissue.

Our goal for this project was to create an efficient and user-friendly tool for inspecting and analyzing measurement da within a single desktop application.

## Software Requirements

| Requirements | Details|
| ------------- | ------------- |
| Operating system  | macOS or Windows 10/11 (We haven't tested this application on Linux)  |
| Python  | Version 3.14  |
| Package and Project Manager  | uv  |
| Internet Connection  | Required for downloading dependencies during the first launch. |

## How to Run the Application

### 1. Clone the repository to your device

Use the following command to clone the repository to your local device:

``git clone https://github.com/JanielHuotari/Industrial-Project.git``

### 2. Install the required Python version 

This application is developed using uv for Python environment and dependency management. Therefore, [uv](https://docs.astral.sh/uv/) is required to set up and run the application.

Once uv is installed, use the following command to install the required Python version:

``uv python install 3.14``

#### If your device does not recognize uv as a command

1. Close any open terminals and code editors.

2. Open a new PowerShell window.

3. Execute the following command:
   
     ``powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"``

This will install uv and configure the necessary PATH settings. Make sure to follow any instructions displayed in PowerShell.

Once the installation is complete, reopen your terminal or code editor, navigate to the project root directory, and run the following command again:

``uv python install 3.14``

### 3. Install the required dependencies and packages

After successfully installing the required Python version, run the following command:

``uv sync``

This command uses [uv](https://docs.astral.sh/uv/) to install all the dependencies and packages required by the application.

### 4. Run the application

After completing the previous steps, you should be able to run the application using the following command:

``uv run signal_app``

