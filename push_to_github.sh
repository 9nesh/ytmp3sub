#!/bin/bash
# Script to push to GitHub after creating the repository

echo "🚀 YouTube Subtitle Downloader - GitHub Push Script"
echo ""
echo "Before running this script:"
echo "1. Go to https://github.com/new"
echo "2. Create a new repository named 'ytmp3sub' (or your preferred name)"
echo "3. DO NOT initialize with README, .gitignore, or license"
echo "4. Copy the repository URL (e.g., https://github.com/YOUR_USERNAME/ytmp3sub.git)"
echo ""
read -p "Enter your GitHub repository URL: " repo_url

if [ -z "$repo_url" ]; then
    echo "❌ No URL provided. Exiting."
    exit 1
fi

echo ""
echo "📦 Adding remote and pushing..."
git remote add origin "$repo_url" 2>/dev/null || git remote set-url origin "$repo_url"
git branch -M main
git push -u origin main

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ Successfully pushed to GitHub!"
    echo "🌐 View your repo at: $repo_url"
else
    echo ""
    echo "❌ Error pushing to GitHub. Please check:"
    echo "   - Your repository URL is correct"
    echo "   - You have push access to the repository"
    echo "   - Your GitHub credentials are set up"
fi

