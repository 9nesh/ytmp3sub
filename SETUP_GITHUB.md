# GitHub Repository Setup

## Steps to push to GitHub:

1. **Create a new repository on GitHub:**
   - Go to https://github.com/new
   - Repository name: `ytmp3sub` (or any name you prefer)
   - Description: "YouTube subtitle downloader and transcriber web app"
   - Choose Public or Private
   - **DO NOT** initialize with README, .gitignore, or license (we already have these)
   - Click "Create repository"

2. **After creating the repo, GitHub will show you commands. Run these:**

```bash
git remote add origin https://github.com/YOUR_USERNAME/ytmp3sub.git
git branch -M main
git push -u origin main
```

Replace `YOUR_USERNAME` with your GitHub username.

## Alternative: If you have GitHub CLI installed

```bash
gh repo create ytmp3sub --public --source=. --remote=origin --push
```

