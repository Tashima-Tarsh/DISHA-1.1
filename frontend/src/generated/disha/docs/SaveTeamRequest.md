
# SaveTeamRequest


## Properties

Name | Type
------------ | -------------
`matchId` | string
`teamName` | string
`mode` | string
`lineupPayload` | { [key: string]: any; }
`creditsConsumed` | number
`expectedPoints` | number

## Example

```typescript
import type { SaveTeamRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "teamName": null,
  "mode": null,
  "lineupPayload": null,
  "creditsConsumed": null,
  "expectedPoints": null,
} satisfies SaveTeamRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as SaveTeamRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


