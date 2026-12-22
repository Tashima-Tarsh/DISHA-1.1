
# MatchRegisterRequest


## Properties

Name | Type
------------ | -------------
`matchId` | string
`competition` | string
`format` | string
`matchDate` | string
`homeTeam` | string
`awayTeam` | string
`venue` | string
`venueCity` | string
`source` | string
`observationTimestamp` | string

## Example

```typescript
import type { MatchRegisterRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "competition": null,
  "format": null,
  "matchDate": null,
  "homeTeam": null,
  "awayTeam": null,
  "venue": null,
  "venueCity": null,
  "source": null,
  "observationTimestamp": null,
} satisfies MatchRegisterRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as MatchRegisterRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


