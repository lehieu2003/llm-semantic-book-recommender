# Vercel Deployment Guide

This guide will help you deploy your Book Recommendation API to Vercel.

## Prerequisites

1. A Vercel account (sign up at [vercel.com](https://vercel.com) if you don't have one)
2. Vercel CLI installed (optional, for local testing)
3. Git repository with your code

## Deployment Steps

### 1. Install Vercel CLI (Optional)

```bash
npm install -g vercel
```

### 2. Login to Vercel (Optional)

```bash
vercel login
```

### 3. Deploy to Vercel

There are two ways to deploy your application:

#### Option 1: Deploy via Vercel Dashboard

1. Push your code to a Git repository (GitHub, GitLab, or Bitbucket)
2. Go to the [Vercel Dashboard](https://vercel.com/dashboard)
3. Click "Import Project"
4. Select "Import Git Repository" and choose your repository
5. Configure the project settings:
   - Framework Preset: Select "Other"
   - Root Directory: Select the directory with your `vercel.json` file
   - Build Command: Leave empty (defined in vercel.json)
   - Output Directory: Leave empty
   - Install Command: `pip install -r requirements.txt`
6. Add Environment Variables:
   - Add all variables from your `.env` file to the Vercel environment variables section
   - Make sure to add sensitive information like API keys and database credentials
7. Click "Deploy"

#### Option 2: Deploy via Vercel CLI

1. Navigate to your project directory
2. Run:

```bash
vercel
```

3. Follow the prompts to configure your project
4. For production deployment, use:

```bash
vercel --prod
```

### 4. Configure Environment Variables

After deployment, make sure to add all your environment variables from your `.env` file to the Vercel project:

1. Go to your project in the Vercel Dashboard
2. Go to "Settings" > "Environment Variables"
3. Add all the necessary environment variables

### 5. Check Deployment

1. After deployment, Vercel will provide you with a URL for your API
2. Visit `{your-deployment-url}/docs` to check if the Swagger documentation is working

### 6. Troubleshooting

If you encounter any issues:

1. Check the Vercel deployment logs
2. Make sure all environment variables are correctly set
3. Verify that all dependencies in `requirements.txt` are compatible with Vercel
4. Confirm that your database is accessible from Vercel's servers (may need to adjust network settings)

### Important Notes

- Vercel has a maximum execution time of 10 seconds for serverless functions on the free tier
- For ML models, consider using edge functions or storing pre-computed embeddings
- Large dependencies (like full ML models) might need to be loaded from external storage or use smaller versions

## Further Optimization

For better performance, consider:

1. Using edge caching for frequently accessed endpoints
2. Optimizing your ML models or using smaller versions
3. Using Vercel's edge functions for location-based optimizations
4. Setting up proper CORS headers for your frontend domains
