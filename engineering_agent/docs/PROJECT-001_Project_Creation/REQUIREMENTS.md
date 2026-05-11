# Project Creation & Management Requirements

## 1. Overview
This document outlines the requirements for implementing project state management and the project creation flow. The goal is to allow users to create isolated workspaces (projects) with persistent state tracking.

## 2. State Management

### 2.1. Persistent Application State
The application must maintain a persistent state file (e.g., `app-config.json` in the user data directory) to track:
- **`lastOpenedProjectId`**: The ID of the project that was open when the application was last closed.
- **`recentProjects`**: A list of recently accessed projects, containing:
    - `id`: Unique Project ID.
    - `name`: Display name of the project.
    - `path`: Absolute path to the project directory.
    - `lastModified`: Timestamp.

### 2.2. Initialization Flow
1.  **App Start**:
    - Check for `lastOpenedProjectId`.
    - **If found**: Attempt to load the project. If the project directory exists, route directly to the workspace.
    - **If not found** (or invalid): Route to the **Project Initialization Page**.

## 3. Project Initialization Page
This page is the entry point when no project is active.

### 3.1. UI Elements
- **"Open Project" Button**: Opens a system dialog to select an existing project folder.
- **"Create New Project" Button**: Initiates the new project creation flow.
- **Recent Projects List**: Display a list of recently opened projects for quick access.

## 4. Create New Project Flow

### 4.1. Process
1.  User clicks "Create New Project".
2.  **Project ID Generation**: Generate a unique `project_id` (UUID v4).
3.  **Directory Creation**:
    - **Root Location**: Defaults to `~/Documents/UseItAgent/Projects` (or user-configurable via settings).
    - **Project Folder**: Create a folder named `{project_id}` (or a user-friendly name, with the ID stored in metadata). *Decision: Use ID for uniqueness, or Name with ID fallback? Let's use `Project_{ShortID}` or user-provided name sanitized for filesystem.*
4.  **Subfolder Structure**:
    Inside the project folder, create the following standard directories:
    - `uploads/` (User provided files)
    - `outputs/` (System generated results)
    - `downloads/` (External resources)
    - `workspace/` (Active working directory for agents)
5.  **Metadata**: Create a `project.json` inside the root to store project-specific settings.

### 4.2. Post-Creation
- Automatically switch the application context to this new project.
- Update `app-config.json` with the new project as `lastOpenedProjectId`.
- Navigate to the main workspace route.

## 5. Routing & Context

### 5.1. URL Structure
Routes should reflect the current project context to allow for deep linking (if applicable) and clarity.
- `/:projectId/workspace`
- `/:projectId/chat`
- `/` (Redirects to last open or Init page)

### 5.2. Frontend Architecture
- **`ProjectContext`**: A React Context provider wrapping the application.
    - `currentProject`: Object containing ID, path, etc.
    - `setProject(id)`: Switch project.
    - `createNewProject()`: Async function to handle creation.

## 6. Directory Naming Convention
Refined folder names for clarity:
- `user_upload` -> **`uploads`**
- `useit_output` -> **`outputs`**
- `useit_download` -> **`downloads`**
- `workspace` -> **`workspace`**

