import { defineConfig } from 'vite-plus';

export default defineConfig({
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts'],
  },
  lint: {
    plugins: ['eslint', 'typescript', 'unicorn', 'oxc', 'react'],
    options: {
      typeAware: false,
      typeCheck: false,
      reportUnusedDisableDirectives: 'error',
    },
    rules: {
      'typescript/consistent-type-imports': [
        'error',
        { disallowTypeAnnotations: false, fixStyle: 'inline-type-imports' },
      ],
      'eslint/prefer-const': 'error',
      'eslint/no-unused-vars': 'error',
      'typescript/no-explicit-any': 'warn',
      'react/no-danger': 'error',
    },
  },
  fmt: {
    printWidth: 100,
    tabWidth: 2,
    useTabs: false,
    singleQuote: true,
    jsxSingleQuote: true,
    semi: true,
    trailingComma: 'all',
    sortImports: {
      sortSideEffects: false,
    },
  },
});
