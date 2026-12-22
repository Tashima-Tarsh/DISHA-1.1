
# PublicInningsScore


## Properties

Name | Type
------------ | -------------
`innings` | number
`team` | string
`runs` | number
`wickets` | number
`legalBalls` | number

## Example

```typescript
import type { PublicInningsScore } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "innings": null,
  "team": null,
  "runs": null,
  "wickets": null,
  "legalBalls": null,
} satisfies PublicInningsScore

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as PublicInningsScore
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


