
# MatchupDataRequest


## Properties

Name | Type
------------ | -------------
`matchId` | string
`matchups` | [Array&lt;MatchupRecord&gt;](MatchupRecord.md)
`source` | string

## Example

```typescript
import type { MatchupDataRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "matchups": null,
  "source": null,
} satisfies MatchupDataRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as MatchupDataRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


